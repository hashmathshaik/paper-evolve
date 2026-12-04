const $ = id => document.getElementById(id),
  fmt = n => Number(n).toLocaleString();
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function stat(value, label) {
  const span = el('span');
  span.append(el('strong', fmt(value)), label);
  return span;
}
function card(cluster) {
  const box = el('details', undefined, 'cluster-card'),
    head = el('summary'),
    list = el('ol'),
    done = cluster.pairs ? Math.round((100 * cluster.reviewed_pairs) / cluster.pairs) : 0,
    bar = el('span', undefined, 'cluster-bar'),
    fill = el('i');
  fill.style.width = done + '%';
  bar.append(fill);
  head.append(
    el('strong', cluster.name),
    el(
      'span',
      `${cluster.papers.length} papers · ${fmt(cluster.reviewed_pairs)} of ${fmt(cluster.pairs)} pairs reviewed · by ${cluster.curator}`,
      'small muted',
    ),
    bar,
  );
  for (const paper of cluster.papers) {
    const item = el('li', paper.year + ' · '),
      link = el('a', paper.title);
    link.href = 'index.html#evolution?paper=' + encodeURIComponent(paper.url);
    item.append(link);
    list.append(item);
  }
  box.append(head);
  if (cluster.description) box.append(el('p', cluster.description, 'small'));
  box.append(list, el('code', `python3 paper_evolve.py next --cluster ${cluster.id} --name "Your name" --tool "Your agent / model"`, 'cluster-command'));
  return box;
}
function areas(topics, query) {
  const words = query.trim().toLowerCase(),
    groups = new Map();
  for (const topic of topics) {
    if (words && !(topic.name + ' ' + topic.area).toLowerCase().includes(words)) continue;
    if (!groups.has(topic.area)) groups.set(topic.area, []);
    groups.get(topic.area).push(topic);
  }
  const blocks = [...groups].sort().map(([area, rows]) => {
    const block = el('div', undefined, 'area-block');
    block.append(el('h3', area === 'Unclustered' ? 'Uncategorized' : area));
    for (const topic of rows.sort((a, b) => b.papers - a.papers)) {
      const link = el('a', undefined, 'area-row');
      link.href = 'contribute.html?topic=' + encodeURIComponent(topic.name);
      link.append(el('span', topic.name === 'Unclustered' ? 'Uncategorized research' : topic.name), el('span', fmt(topic.papers) + ' papers', 'small muted'));
      block.append(link);
    }
    return block;
  });
  $('area-list').replaceChildren(...(blocks.length ? blocks : [el('p', 'No area matches.', 'muted')]));
}
$('own-commands').value =
  'python3 paper_evolve.py find "words from a title"\n' +
  'python3 paper_evolve.py embeddings get\n' +
  'python3 paper_evolve.py cluster suggest --paper "A paper you care about" --grow 20\n' +
  'python3 paper_evolve.py cluster create --name "Your cluster" --by "Your name" --paper "A paper you care about" --grow 20\n' +
  'python3 paper_evolve.py next --cluster your-cluster --name "Your name" --tool "Your agent / model"';
$('copy-own').onclick = async () => {
  try {
    await navigator.clipboard.writeText($('own-commands').value);
    $('own-status').textContent = 'Commands copied. Run them from your clone of the repository.';
  } catch {
    $('own-commands').focus();
    $('own-commands').select();
  }
};
async function start() {
  const response = await fetch('evolve/generated/clusters.json', { cache: 'no-cache' });
  if (!response.ok) throw new Error('clusters');
  const { clusters, topics = [] } = await response.json();
  $('cluster-stats').replaceChildren(
    stat(clusters.length, 'contributor clusters'),
    stat(
      clusters.reduce((sum, c) => sum + c.papers.length, 0),
      'papers in them',
    ),
    stat(topics.length, 'research areas from the collection'),
  );
  $('cluster-list').replaceChildren(
    ...(clusters.length ? clusters.map(card) : [el('p', 'No contributor clusters yet. Yours can be the first: see below.', 'muted')]),
  );
  areas(topics, '');
  $('area-search').oninput = event => areas(topics, event.target.value);
}
start().catch(() => ($('cluster-stats').textContent = 'Clusters could not be loaded.'));
