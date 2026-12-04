import hashlib
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import community_edges as C
import contribution_agent as G
import contribution_claims as K
import contribution_clusters as U
import contribution_embeddings as E
import contribution_proposals as X
import contribution_workspace as W
import contributors
import mcp_server as M

PAPERS = [('Oracle gradients for convex games', 2019, 'https://papers.nips.cc/paper/2019/hash/aaa-Abstract.html'),
          ('Faster oracle gradients with momentum', 2022, 'https://proceedings.mlr.press/v162/bbb22a.html'),
          ('Protein folding with diffusion', 2023, 'https://openreview.net/forum?id=ccc')]


class AgentFriendlyContribution(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'evolve/generated/abstracts').mkdir(parents=True)
        (self.root / 'evolve/corpus.json').write_text(json.dumps(
            [{'t': t, 'y': y, 'u': u, 'v': 'x', 'mega': 'Optimization', 'topic': 'Oracle methods', 'leaf': ''} for t, y, u in PAPERS]))
        (self.root / 'evolve/generated/abstracts/meta.json').write_text(json.dumps({'shard_size': 2}))
        for shard in range(2):
            rows = [{'url': u, 'abstract': f'We study {t.lower()} and report what changes.'} for t, y, u in PAPERS[shard * 2:shard * 2 + 2]]
            (self.root / f'evolve/generated/abstracts/{shard:03d}.json').write_text(json.dumps(rows))
        for name in ('tasks', 'submissions', 'approved'):
            (self.root / 'community' / name).mkdir(parents=True)
        for name in ('REVIEW_PROMPT.md', 'decision.schema.json'):
            (self.root / 'community' / name).write_bytes((ROOT / 'community' / name).read_bytes())

    def submit(self, pack_name, name='Ada'):
        pack = C.read_json(self.root / 'community/tasks' / (pack_name + '.json'))
        task = pack['tasks'][0]
        decision = {**W.blank_decision(), 'reason': 'The full papers share no method, claim or citation.'}
        submission = {'version': C.VERSION, 'contributor': {'name': name, 'tool': 'Reader', 'method': 'manual'},
                      'decisions': [{'task_id': task['id'], 'task_sha256': task['sha256'], 'decision': decision}]}
        C.validate_submission(pack, submission)
        (self.root / 'community/submissions' / (pack_name + '-ada-12345678.json')).write_text(json.dumps({'pack': pack_name, 'submission': submission}))
        return pack, submission

    def test_a_submitted_task_is_no_longer_offered(self):
        made = X.propose(PAPERS[0][0], PAPERS[1][0], self.root)
        pack = C.read_json(self.root / made['path'])
        self.assertEqual(W.available_tasks(made['pack'], pack, self.root), [made['task_id']])
        self.submit(made['pack'])
        self.assertEqual(W.available_tasks(made['pack'], pack, self.root), [])
        self.assertGreater(W.reading_tokens(pack['tasks'][0])['with_full_papers'], 2 * W.PAPER_TOKENS)

    def test_open_pull_requests_mark_packs_as_claimed_and_failures_are_soft(self):
        (self.root / 'community/project.json').write_text(json.dumps({'repository': 'owner/repo'}))
        pages = {'https://api.github.com/repos/owner/repo/pulls?state=open&per_page=100': [{'number': 7, 'html_url': 'https://github.com/owner/repo/pull/7'}],
                 'https://api.github.com/repos/owner/repo/pulls/7/files?per_page=100': [
                     {'filename': 'community/submissions/oracle-methods-abc-ada-12345678.json'}, {'filename': 'README.md'}]}
        claims = K.open_claims(self.root, pages.__getitem__)
        self.assertTrue(claims['checked'])
        self.assertEqual(K.claimed('oracle-methods-abc', claims), 'https://github.com/owner/repo/pull/7')
        self.assertIsNone(K.claimed('oracle-methods', {'submissions': {'oracle-methodsX-ada-1': 'u'}}))

        def offline(url):
            raise OSError('no network')
        self.assertFalse(K.open_claims(self.root, offline)['checked'])
        (self.root / 'community/project.json').write_text(json.dumps({'repository': ''}))
        with mock.patch.dict('os.environ', {}, clear=True):
            self.assertFalse(K.open_claims(self.root, pages.__getitem__)['checked'])

    def test_cluster_ranks_pairs_and_turns_the_next_one_into_a_task(self):
        made = U.save('Oracle methods and beyond', 'Ada', 'manual', [p[0] for p in PAPERS], 'Estimators.', self.root)
        self.assertEqual((made['cluster'], made['papers'], made['pushed']), ('oracle-methods-and-beyond', 3, False))
        self.assertEqual(list(U.every(self.root)), ['oracle-methods-and-beyond'])
        rows = U.pairs(made['cluster'], self.root)
        self.assertEqual(len(rows), 3)  # only earlier-to-later pairs
        self.assertEqual((rows[0]['earlier']['title'], rows[0]['later']['title'], rows[0]['state']), (PAPERS[0][0], PAPERS[1][0], 'new'))
        (pack, task), = U.take(made['cluster'], 1, self.root)
        X.verify(pack, C.read_json(self.root / 'community/tasks' / (pack + '.json')), self.root)
        self.assertEqual(task, rows[0]['task'])
        self.submit(pack)
        self.assertEqual(U.pairs(made['cluster'], self.root)[0]['state'], 'reviewed')
        self.assertNotEqual(U.take(made['cluster'], 1, self.root)[0][1], task)
        exported = U.export(self.root)[0]
        self.assertEqual((exported['pairs'], exported['reviewed_pairs'], exported['curator']), (3, 1, 'Ada'))
        with self.assertRaisesRegex(ValueError, 'already exists'):
            U.save('Oracle methods and beyond', 'Ada', 'manual', [p[0] for p in PAPERS], '', self.root)
        path = self.root / made['path']
        document = C.read_json(path)
        path.write_text(json.dumps({**document, 'papers': document['papers'] + ['paper-not-in-the-collection']}))
        with self.assertRaisesRegex(ValueError, 'in the collection'):
            U.every(self.root)

    def test_leaderboard_counts_accepted_and_waiting_contributions(self):
        first, second = X.propose(PAPERS[0][0], PAPERS[1][0], self.root), X.propose(PAPERS[0][0], PAPERS[2][0], self.root)
        pack, submission = self.submit(first['pack'])
        C.accept(pack, submission, self.root / 'community/approved/one.json', 'Maintainer', 'human', 'Read both papers.')
        self.submit(second['pack'], name='ada ')
        board = contributors.export(self.root)
        self.assertEqual(board['contributors'], [{'name': 'Ada', 'contributions': 1, 'connections': 0, 'awaiting_review': 1,
                                                 'clusters': 0, 'latest': board['contributors'][0]['latest']}])
        self.assertEqual(json.loads((self.root / 'evolve/generated/contributors.json').read_text())['totals']['contributions'], 1)

    def test_budget_stops_the_run_and_only_claude_can_be_budgeted(self):
        packs = [X.propose(PAPERS[0][0], PAPERS[i][0], self.root)['pack'] for i in (1, 2)]
        report = json.dumps({'total_cost_usd': 0.6, 'result': 'done', 'usage': {
            'input_tokens': 10, 'cache_creation_input_tokens': 5, 'cache_read_input_tokens': 100, 'output_tokens': 7}})
        calls = []

        def execute(command, **options):
            calls.append(command)
            return SimpleNamespace(stdout='2.1.0 (Claude Code)' if command[1] == '--version' else report, returncode=0)
        with mock.patch.object(G.shutil, 'which', return_value='/bin/claude'), mock.patch('builtins.print'):
            summary = G.run(packs, 'Ada', root=self.root, execute=execute, budget=0.5)
        self.assertEqual(len(calls), 2)  # version, then one review; the second pack never starts
        self.assertEqual(calls[1][calls[1].index('--max-budget-usd') + 1], '0.5000')
        self.assertIn('Budget reached', summary['packs'][0]['error'])
        self.assertIn('skipped', summary['packs'][1])
        self.assertEqual(summary['budget'], {'usd_allowed': 0.5, 'usd': 0.6, 'input_tokens': 15, 'cached_input_tokens': 100, 'output_tokens': 7})
        with self.assertRaisesRegex(ValueError, 'needs --agent claude'):
            G.run(packs, 'Ada', agent='codex', root=self.root, execute=execute, budget=0.5)

    def test_reading_finds_where_the_later_paper_cites_the_earlier_one(self):
        import contribution_sources as S
        numbered = ['Intro. Prior agents infer hidden states with dedicated modules [12]. Others cluster partners [3, 12, 19]. We differ.',
                    'Method text with [120] and [1] only.',
                    'References [11] A. Other. Unrelated work. 2017. [12] N. Rabinowitz, F. Perbet. Machine theory of mind. ICML, 2018. [13] B. Else. More.']
        found = S.citation_markers(numbered, 'Machine Theory of Mind', 2018)
        self.assertEqual((found['style'], found['reference_page']), ('numbered', 3))
        hits = [h for pattern in found['patterns'] for h in S.windows(numbered, pattern)]
        self.assertEqual([h['page'] for h in hits], [1, 3])  # both [12] and [3, 12, 19] on page 1 merge; never [120]
        self.assertIn('[3, 12, 19]', hits[0]['text'])
        named = ['Coordination through actions (Carroll et al., 2019; Lupu et al., 2021) is common. Shah et al. (2019) differ.',
                 'References Carroll, M., Shah, R., Ho, M. On the utility of learning about humans for human-AI coordination. NeurIPS, 2019. '
                 + 'x ' * 250 + 'Shah, D. Another paper entirely. 2019.']
        found = S.citation_markers(named, 'On the Utility of Learning about Humans for Human-AI Coordination', 2019)
        self.assertEqual(found['style'], 'author-year')
        hits = [h for pattern in found['patterns'] for h in S.windows(named, pattern)]
        self.assertTrue(any('Carroll et al., 2019' in h['text'] for h in hits))
        self.assertIsNone(S.citation_markers(named, 'A paper that is not cited here', 2019))
        # PMLR pages link their PDFs over http; the same file is fetched over https.
        page = b'<a href="http://proceedings.mlr.press/v80/x18a/x18a.pdf">Download PDF</a>'
        self.assertEqual(S.pdf_url('https://proceedings.mlr.press/v80/x18a.html', lambda url: (page, url)),
                         'https://proceedings.mlr.press/v80/x18a/x18a.pdf')

    def embeddings(self, rows):
        """Write an int8 .npy by hand, as numpy.save would, plus ids.json and the manifest."""
        records, _ = X.corpus(self.root)
        header = "{'descr': '|i1', 'fortran_order': False, 'shape': (%d, %d), }" % (len(rows), len(rows[0]))
        header += ' ' * (63 - (10 + len(header)) % 64) + '\n'
        files = {E.SMALL: b'\x93NUMPY\x01\x00' + struct.pack('<H', len(header)) + header.encode() + bytes(v & 255 for row in rows for v in row),
                 'ids.json': json.dumps({'ids': [r['id'] for r in records]}).encode()}
        (self.root / 'community/embeddings.json').write_text(json.dumps({'release': 'embeddings-v1', 'files': {
            name: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()} for name, data in files.items()}}))
        (self.root / 'community/project.json').write_text(json.dumps({'repository': 'someone/paper-evolve'}))
        return files, [r['id'] for r in records]

    def test_embeddings_download_is_checked_and_nearest_matches_a_slow_cosine(self):
        rows = [[100, 10, 0, -3], [90, 40, 0, 0], [0, 0, 120, 5]]
        files, ids = self.embeddings(rows)
        asked = []
        serve = lambda call, timeout: asked.append(call.full_url) or io.BytesIO(files[call.full_url.rsplit('/', 1)[1]])
        with mock.patch.object(E, 'np', None):
            self.assertIsNone(E.have(self.root))
            with self.assertRaisesRegex(ValueError, 'does not match'):
                E.download(root=self.root, fetch=lambda call, timeout: io.BytesIO(b'tampered'))
            self.assertEqual(list(E.folder(self.root).iterdir()), [])
            self.assertEqual([d['downloaded'] for d in E.download(root=self.root, fetch=serve)], [True, True])
            self.assertEqual(asked[0], 'https://github.com/someone/paper-evolve/releases/download/embeddings-v1/ids.json')
            self.assertEqual([d['downloaded'] for d in E.download(root=self.root, fetch=serve)], [False, False])
            self.assertEqual(E.layout(E.folder(self.root) / E.SMALL)[1:], (3, 4, '|i1'))
            cosine = lambda a, b: sum(x * y for x, y in zip(a, b)) / (sum(x * x for x in a) * sum(y * y for y in b)) ** .5
            plain = E.nearest([ids[0]], 2, self.root)
            self.assertEqual(plain, [(ids[0], 1.0, None), (ids[1], round(cosine(rows[0], rows[1]), 4), ids[0]), (ids[2], round(cosine(rows[0], rows[2]), 4), ids[0])])
            # Two seeds: each other paper is scored against its closest seed.
            self.assertEqual(E.nearest([ids[0], ids[2]], 1, self.root)[2], (ids[1], round(cosine(rows[0], rows[1]), 4), ids[0]))
            grown = U.suggest([PAPERS[2][0]], 2, self.root)
            self.assertEqual([p['title'] for p in grown], [PAPERS[2][0], PAPERS[1][0]])  # cosine 0 beats the first paper's negative one
            self.assertEqual(grown[1]['reached_from'], ids[2])
        if E.np:
            fast = E.nearest([ids[0]], 2, self.root)
            self.assertEqual([n[0] for n in fast], [n[0] for n in plain])
            for a, b in zip(fast, plain):self.assertAlmostEqual(a[1], b[1], places=3)

    def test_mcp_server_lists_tools_and_confines_workspaces(self):
        hello = M.answer({'method': 'initialize', 'params': {'protocolVersion': '2024-11-05'}})
        self.assertEqual((hello['protocolVersion'], hello['capabilities']), ('2024-11-05', {'tools': {}}))
        tools = M.answer({'method': 'tools/list'})['tools']
        self.assertIn('next_work', [t['name'] for t in tools])
        self.assertTrue(all(set(t['inputSchema']['required']) <= set(t['inputSchema']['properties']) for t in tools))
        bad = M.answer({'method': 'tools/call', 'params': {'name': 'check', 'arguments': {'workspace': '../..'}}})
        self.assertTrue(bad['isError'])
        with self.assertRaises(LookupError):
            M.answer({'method': 'resources/list'})


if __name__ == '__main__':
    unittest.main()
