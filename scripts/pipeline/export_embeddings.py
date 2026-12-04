"""Export the cached Voyage vectors as plain .npy files contributors can download.

Maintainer-only (needs numpy and the local Voyage cache). Writes to work/embeddings/:
  voyage-4-large-2048.f16.npy  (N, 2048) float16, unit length, every dimension Voyage returned
  voyage-4-large-512.i8.npy    (N, 512)  int8, first 512 dimensions (Matryoshka prefix) renormalised and scaled to ±127
  ids.json                     paper ID of each row, in evolve/corpus.json order
and community/embeddings.json, the manifest (file sizes and SHA-256) that the download command checks.

Run: .venv-voyage/bin/python scripts/pipeline/export_embeddings.py [path/to/cache.sqlite3]
"""
import hashlib, json, sqlite3, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # shared modules live in scripts/
from voyage_pipeline import ROOT, read_records

CACHE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'work/voyage/cache.sqlite3'
OUT = ROOT / 'work/embeddings'; OUT.mkdir(parents=True, exist_ok=True)
MODEL, FULL, SMALL, RELEASE = 'voyage-4-large', 2048, 512, 'embeddings-v1'
SEED = 0; rng = np.random.default_rng(SEED); print('seed', SEED, 'cache', CACHE)

records = read_records('corpus')
wanted = {r['id'] for r in records}
latest = {}
db = sqlite3.connect(CACHE)
for pid, blob in db.execute("SELECT paper_id,vector FROM vectors WHERE dimension=? AND json_extract(metadata,'$.model')=? ORDER BY rowid", (FULL, MODEL)):
    if pid in wanted: latest[pid] = blob  # a re-embedded paper keeps its newest vector, as in edges_knn.py
ids = [r['id'] for r in records if r['id'] in latest]
print('corpus papers', len(records), '| with a vector', len(ids), '| without', len(records) - len(ids))
X = np.frombuffer(b''.join(latest[i] for i in ids), dtype='<f4').reshape(len(ids), FULL).copy()  # (N, 2048)
del latest
X /= np.linalg.norm(X, axis=1, keepdims=True)
full = X.astype('<f2')  # (N, 2048)
small = X[:, :SMALL] / np.linalg.norm(X[:, :SMALL], axis=1, keepdims=True)  # (N, 512)
small = np.round(small * (127 / np.abs(small).max())).astype(np.int8)  # one scale for the whole file, so cosine is unchanged up to rounding


def top(A, queries, k=10):
    """Exact cosine top-k of the given rows against all rows of A, self excluded. -> (Q, k)"""
    A = A.astype('f4'); A /= np.linalg.norm(A, axis=1, keepdims=True)
    found = np.empty((len(queries), k), dtype=np.int64)
    for s in range(0, len(queries), 500):
        q = queries[s:s + 500]
        with np.errstate(all='ignore'):  # Accelerate raises spurious float warnings in matmul on Apple silicon
            S = A[q] @ A.T  # (B, N)
        S[np.arange(len(q)), q] = -np.inf
        part = np.argpartition(-S, k, axis=1)[:, :k]
        found[s:s + 500] = np.take_along_axis(part, np.argsort(-np.take_along_axis(S, part, 1), 1), 1)
    return found


# How much do float16 and the 512-dimension int8 prefix change the neighbours? Reference: float32, 2048 dimensions.
queries = rng.choice(len(ids), 2000, replace=False); t = time.time()
reference = top(X, queries)
overlap = lambda found: np.mean([len(set(a) & set(b)) / 10 for a, b in zip(reference, found)])
print(f'top-10 overlap with float32/2048 on {len(queries)} random papers: float16/2048 {overlap(top(full, queries)):.4f} | int8/512 {overlap(top(small, queries)):.4f} | {time.time() - t:.0f}s')
print(f'same nearest paper: float16/2048 {np.mean(top(full, queries, 1) == reference[:, :1]):.4f} | int8/512 {np.mean(top(small, queries, 1) == reference[:, :1]):.4f}')
wide = top(small, queries, 30)
print(f'true top-10 found inside the int8/512 top-30: {np.mean([len(set(a) & set(b)) / 10 for a, b in zip(reference, wide)]):.4f}')

files = {}
for name, array in ((f'{MODEL}-{FULL}.f16.npy', full), (f'{MODEL}-{SMALL}.i8.npy', small)):
    np.save(OUT / name, array); files[name] = {'dimension': array.shape[1], 'dtype': str(array.dtype)}
(OUT / 'ids.json').write_text(json.dumps({'model': MODEL, 'papers': len(ids), 'ids': ids}, separators=(',', ':')))
files['ids.json'] = {}
for name, entry in files.items():
    data = (OUT / name).read_bytes()
    entry.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    print(name, f'{len(data):,} bytes', entry['sha256'])
manifest = {'release': RELEASE, 'model': MODEL, 'input': 'title, then the abstract when the collection has one', 'papers': len(ids),
            'rows': 'ids.json lists the paper ID of each row', 'files': files}
(ROOT / 'community/embeddings.json').write_text(json.dumps(manifest, indent=2) + '\n')
print('wrote community/embeddings.json')
