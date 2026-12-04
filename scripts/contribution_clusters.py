"""Contributor-defined clusters: a named set of papers someone picked, kept as one small JSON file.

A cluster adds no papers and no connections. It says "these belong together"
and gives an agent a bounded place to look. Candidate pairs inside it are
ranked by shared vocabulary, so tokens go to the likeliest links first; the
ranking only orders the work and is never evidence for a connection.
"""
import hashlib
import heapq
import json
import re
from pathlib import Path
import community_edges as C
import contribution_proposals as P
import contribution_workspace as W
from voyage_pipeline import ROOT, atomic_json

VERSION = 'paper-evolve-cluster-v1'
MOST = 200  # papers in one cluster; 200 papers already give up to 19,900 pairs
STOP = set('''about above after again also among based been being between both could does each from have having however
into more most much must other over such than that their them then there these they this those through under using
very were what when where which while with within without would paper propose proposed present method methods approach
results show shows model models learning data task tasks performance problem work novel existing'''.split())


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.casefold()).strip('-')[:80]


def path_of(identity, root=ROOT):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}', str(identity)):
        raise ValueError('A cluster ID uses lowercase letters, digits and hyphens.')
    return Path(root) / 'community/clusters' / (identity + '.json')


def read(identity, root=ROOT):
    path = path_of(identity, root)
    if not path.is_file():
        raise ValueError(f'Unknown cluster {identity}. List them with: cluster list')
    return C.read_json(path)


def validate(identity, document, known):
    """known: the set of paper IDs in the collection."""
    text = lambda value, most: isinstance(value, str) and len(value.strip()) <= most
    if not isinstance(document, dict) or set(document) != {'version', 'name', 'description', 'curator', 'papers'} or document['version'] != VERSION:
        raise ValueError(f'{identity}: unsupported cluster format.')
    curator = document['curator']
    if (not text(document['name'], 120) or len(document['name'].strip()) < 3 or slug(document['name']) != identity
            or not text(document['description'], 600)):
        raise ValueError(f'{identity}: a cluster needs a 3–120 character name matching its filename and a description of at most 600 characters.')
    if not isinstance(curator, dict) or set(curator) != {'name', 'tool'} or not all(text(v, 300) and v.strip() for v in curator.values()):
        raise ValueError(f'{identity}: record who curated the cluster and the tool used, or "manual".')
    papers = document['papers']
    if (not isinstance(papers, list) or not 2 <= len(papers) <= MOST or len(set(papers)) != len(papers)
            or not all(isinstance(p, str) and p in known for p in papers)):
        raise ValueError(f'{identity}: list 2–{MOST} different papers that are in the collection, by paper ID.')
    return document


def resolve(queries, records, raw):
    chosen = []
    for query in queries:
        hits = P.find(query, records, raw)
        if len(hits) != 1:
            shown = '\n'.join(f"  {records[i]['id']}  {records[i]['year']}  {records[i]['title']}" for i in hits[:8])
            raise ValueError(f'"{query}": ' + (f'{len(hits)} papers match; use one of these IDs:\n{shown}' if hits else 'no paper matches. Try the find command.'))
        if records[hits[0]]['id'] not in chosen:chosen.append(records[hits[0]]['id'])
    return chosen


def suggest(queries, size=20, root=ROOT):
    """Grow a set of papers outward from one or more seeds, closest first.

    With the embeddings downloaded (paper_evolve.py embeddings get) this is an
    exact search: the papers with the highest cosine similarity to any seed.

    Without them it uses what the repository already publishes for every paper:
    its five nearest neighbours by embedding similarity (evolve/generated/edges,
    model named in its meta.json) and its reviewed connections. Best-first
    search: a paper's score is the similarity of the link that reached it times
    the score of the paper it was reached from, so the set stays near the seeds
    instead of drifting. Reviewed connections count as similarity 0.95.
    """
    import contribution_embeddings as E
    root = Path(root)
    if not 2 <= size <= MOST:raise ValueError(f'Ask for 2–{MOST} papers.')
    records, raw = P.corpus(root)
    if E.have(root):
        index = {r['id']: i for i, r in enumerate(records)}
        seeds = resolve(queries, records, raw)
        near = [n for n in E.nearest(seeds, size, root) if n[0] in index][:size]
        return [{**P.describe(index[identity], records, raw), 'closeness': round(similarity, 3), 'reached_from': seed} for identity, similarity, seed in near]
    folder = root / 'evolve/generated/edges'
    step = json.loads((folder / 'meta.json').read_text())['shard_size']
    shards = {}

    def links(i):
        if i // step not in shards:shards[i // step] = json.loads((folder / f'{i // step:03d}.json').read_text())
        row = shards[i // step].get(str(i), {})
        return [(j, s) for j, s in row.get('s', [])] + [(c[0], .95) for c in row.get('c', [])]

    index = {r['id']: i for i, r in enumerate(records)}
    seeds = [index[p] for p in resolve(queries, records, raw)]
    queue = [(-1.0, i, None) for i in seeds]
    heapq.heapify(queue)
    chosen = {}
    while queue and len(chosen) < size:
        score, i, parent = heapq.heappop(queue)
        if i in chosen:continue
        chosen[i] = {**P.describe(i, records, raw), 'closeness': round(-score, 3), 'reached_from': records[parent]['id'] if parent is not None else None}
        for j, similarity in links(i):
            if j not in chosen:heapq.heappush(queue, (score * similarity, j, i))
    return list(chosen.values())


def save(name, curator, tool, queries, description='', root=ROOT, extend=None, grow=0):
    """Create a cluster, or with extend=ID add papers to one that is not merged yet. grow=N fills it to N papers from the seeds' neighbours."""
    root = Path(root)
    records, raw = P.corpus(root)
    if grow and not extend:queries = [p['id'] for p in suggest(queries, grow, root)]
    if extend:
        document = read(extend, root)
        identity, queries = extend, document['papers'] + list(queries)
    else:
        identity = slug(name)
        document = {'version': VERSION, 'name': name.strip(), 'description': description.strip(),
                    'curator': {'name': curator.strip(), 'tool': tool.strip()}, 'papers': []}
        if path_of(identity, root).exists():
            raise ValueError(f'Cluster {identity} already exists. Add papers with: cluster add --cluster {identity} --paper …')
    document['papers'] = resolve(queries, records, raw)
    validate(identity, document, {r['id'] for r in records})
    path = path_of(identity, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(path, document)
    relative = path.relative_to(root).as_posix()
    return {'cluster': identity, 'path': relative, 'papers': len(document['papers']),
            'commands': [f'git switch -c cluster/{identity}', f'git add -- {relative}',
                         f'git commit -m "Cluster: {identity}"', f'git push -u origin cluster/{identity}'],
            'next': f'python paper_evolve.py next --cluster {identity} --name "Your name" --tool "Your agent / model"',
            'pushed': False}


def every(root=ROOT):
    """All committed clusters, validated against the collection. Used by CI and the site build."""
    folder = Path(root) / 'community/clusters'
    paths = sorted(folder.glob('*.json')) if folder.exists() else []
    if not paths:return {}
    records, _ = P.corpus(root)
    known = {r['id'] for r in records}
    return {path.stem: validate(path.stem, C.read_json(path), known) for path in paths}


def task_id(a, b):
    return 'edge-' + hashlib.sha256((a + '|' + b).encode()).hexdigest()[:24]  # the identity community_edges.make_task gives a pair


def words(text):
    return {w for w in re.findall(r'[a-z]{4,}', text.casefold()) if w not in STOP}


def pairs(identity, root=ROOT):
    """Earlier-to-later pairs inside a cluster, likeliest first, with where each one stands."""
    root = Path(root)
    document = read(identity, root)
    records, raw = P.corpus(root)
    index = {r['id']: i for i, r in enumerate(records)}
    chosen = [index[p] for p in document['papers']]
    bag = {i: words(records[i]['title'] + ' ' + P.card(i, records, raw, root)['abstract']) for i in chosen}
    tasks, done = P.issued(root), {identity for identity, _ in W.taken(root)}
    rows = []
    for a in chosen:
        for b in chosen:
            if records[a]['year'] >= records[b]['year']:continue
            key = (records[a]['id'], records[b]['id'])
            pack, task = tasks.get(key, (None, task_id(*key)))
            rows.append({'earlier': P.describe(a, records, raw), 'later': P.describe(b, records, raw),
                         'shared_vocabulary': round(len(bag[a] & bag[b]) / max(1, len(bag[a] | bag[b])), 3),
                         'state': 'reviewed' if task in done else ('task' if pack else 'new'), 'pack': pack, 'task': task})
    rows.sort(key=lambda r: (-r['shared_vocabulary'], r['earlier']['id'], r['later']['id']))
    return rows


def take(identity, count=1, root=ROOT):
    """Turn the next likeliest unreviewed pairs into task packs. Returns [(pack name, task ID)]."""
    root = Path(root)
    taken = []
    for row in pairs(identity, root):
        if len(taken) >= count:break
        if row['state'] == 'reviewed':continue
        pack = row['pack'] or P.propose(row['earlier']['id'], row['later']['id'], root, known=True)['pack']
        if (root / 'work/contributions' / pack / 'workspace.json').exists():continue  # already in progress here
        taken.append((pack, row['task']))
    return taken


def export(root=ROOT, output=None):
    """Public clusters with titles resolved, for the static site."""
    root = Path(root)
    clusters = every(root)
    records, raw = P.corpus(root) if clusters else ([], [])
    index = {r['id']: i for i, r in enumerate(records)}
    done = {identity for identity, _ in W.taken(root)} if clusters else set()
    rows = []
    for identity, document in clusters.items():
        papers = sorted((P.describe(index[p], records, raw) for p in document['papers']), key=lambda p: (p['year'], p['title']))
        ids = [(a['id'], b['id']) for a in papers for b in papers if a['year'] < b['year']]
        reviewed = sum(task_id(a, b) in done for a, b in ids)
        rows.append({'id': identity, 'name': document['name'], 'description': document['description'],
                     'curator': document['curator']['name'], 'papers': papers, 'pairs': len(ids), 'reviewed_pairs': reviewed})
    from contribution_packs import corpus_topics
    topics = [{'name': name, 'area': stats['areas'].most_common(1)[0][0], 'papers': stats['papers']} for name, stats in sorted(corpus_topics(root).items())]
    atomic_json(output or root / 'evolve/generated/clusters.json', {'version': VERSION, 'clusters': rows, 'topics': topics})
    return rows
