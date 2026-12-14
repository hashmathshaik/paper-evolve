"""Leaderboard data for the static site: who contributed what, counted from the committed records."""
from pathlib import Path
import community_edges as C
from voyage_pipeline import ROOT, atomic_json

# Not a person: the assistant-only trial in docs/decisions/018. Its submissions stay in community/submissions
# for maintainer review, but it is left off the public leaderboard and out of its totals.
HIDDEN = {'paper evolve fresh-agent trial'}


def export(root=ROOT, output=None):
    """One row per contributor name. A contribution is one accepted pair review, connected or not.

    Awaiting counts decisions in community/submissions that no acceptance record covers yet.
    """
    root = Path(root)
    people, accepted = {}, set()

    def person(name):
        return people.setdefault(' '.join(name.split()).casefold(), {'name': ' '.join(name.split()), 'contributions': 0, 'connections': 0,
                                                                     'awaiting_review': 0, 'clusters': 0, 'latest': ''})

    for path in sorted((root / 'community/approved').glob('*.json')):
        document = C.read_json(path)
        row = person(document['submission']['contributor']['name'])
        for decision in document['submission']['decisions']:
            accepted.add((decision['task_id'], decision['task_sha256']))
            row['contributions'] += 1
            row['connections'] += bool(decision['decision']['related'])
        row['latest'] = max(row['latest'], document['review'].get('reviewed_at', '')[:10])
    for path in sorted((root / 'community/submissions').glob('*.json')):
        submission = C.read_json(path)['submission']
        person(submission['contributor']['name'])['awaiting_review'] += sum(
            (d['task_id'], d['task_sha256']) not in accepted for d in submission['decisions'])
    for path in sorted((root / 'community/clusters').glob('*.json')):
        person(C.read_json(path)['curator']['name'])['clusters'] += 1
    rows = sorted((row for key, row in people.items() if key not in HIDDEN), key=lambda r: (-r['contributions'], -r['connections'], -r['awaiting_review'], r['name'].casefold()))
    payload = {'contributors': rows, 'totals': {key: sum(r[key] for r in rows) for key in ('contributions', 'connections', 'awaiting_review', 'clusters')}}
    atomic_json(output or root / 'evolve/generated/contributors.json', payload)
    return payload
