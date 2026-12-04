"""Which packs already have an open pull request. Read-only, no credentials, never required.

There is no live backend, so the only shared record of work in flight is the
public list of open pull requests. One unauthenticated request lists them and
one more per pull request lists its files; GitHub allows 60 such requests an
hour. Any failure (offline, rate limit, no repository configured) reports
checked=False and the caller carries on from the committed snapshot.
"""
import json
from pathlib import Path
from urllib import request
import contribution_workspace as W

LIMIT = 40  # pull requests inspected per check, to stay inside the hourly allowance


def get(url):
    call = request.Request(url, headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'paper-evolve-contributor'})
    with request.urlopen(call, timeout=15) as response:
        return json.loads(response.read())


def open_claims(root=W.ROOT, fetch=get):
    from contribution_repository import project
    repository = project(root)['repository']
    if not repository:
        return {'checked': False, 'reason': 'No public repository is set in community/project.json.'}
    base = f'https://api.github.com/repos/{repository}/pulls'
    try:
        pulls = fetch(base + '?state=open&per_page=100')
        files = {}
        for pull in pulls[:LIMIT]:
            for changed in fetch(f"{base}/{pull['number']}/files?per_page=100"):
                name = Path(changed['filename'])
                if name.parent.as_posix() == 'community/submissions' and name.suffix == '.json':
                    files[name.stem] = pull['html_url']
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {'checked': False, 'reason': f'Open pull requests could not be read: {exc}'}
    return {'checked': True, 'open_pull_requests': len(pulls), 'inspected': min(len(pulls), LIMIT), 'submissions': files}


def claimed(pack_id, claims):
    """The pull request already carrying a submission for this pack, if any. Submission files are named PACK-name-hash."""
    return next((url for stem, url in claims.get('submissions', {}).items() if stem.startswith(pack_id + '-')), None)
