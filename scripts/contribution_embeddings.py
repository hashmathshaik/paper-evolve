"""Paper embeddings, for finding the papers nearest to ones you name and building your own clusters.

The vectors are the maintainer's voyage-4-large embeddings of each paper's title
and abstract, published as release assets (too large for the Git history):

  voyage-4-large-512.i8.npy    36 MB   first 512 dimensions, int8. Works with the standard library alone.
  voyage-4-large-2048.f16.npy  290 MB  every dimension, float16. Exact; needs numpy.
  ids.json                     the paper ID of each row

Both are ordinary .npy files: numpy.load reads them directly. community/embeddings.json
pins their size and SHA-256, and a download that does not match is discarded.
Similarity only says two papers are about nearby things. It is never evidence for a connection.
"""
import ast
import hashlib
import json
import operator
import struct
import sys
from array import array
from pathlib import Path
from urllib import request
import community_edges as C
from voyage_pipeline import ROOT

try:
    import numpy as np
except ImportError:  # the small file is searched in plain Python instead
    np = None

SMALL, FULL = 'voyage-4-large-512.i8.npy', 'voyage-4-large-2048.f16.npy'


def manifest(root=ROOT):
    return C.read_json(Path(root) / 'community/embeddings.json')


def folder(root=ROOT):
    return Path(root) / 'work/embeddings'


def have(root=ROOT):
    """The best vector file already downloaded, or None."""
    for name in ((FULL, SMALL) if np else (SMALL,)):
        if (folder(root) / name).is_file() and (folder(root) / 'ids.json').is_file():return name
    return None


def download(full=False, root=ROOT, fetch=request.urlopen):
    """Fetch ids.json and one vector file into work/embeddings/, checking each against the pinned SHA-256."""
    root, document = Path(root), manifest(root)
    repository = C.read_json(root / 'community/project.json')['repository']
    folder(root).mkdir(parents=True, exist_ok=True)
    done = []
    for name in ('ids.json', FULL if full else SMALL):
        entry, target = document['files'][name], folder(root) / name
        if target.is_file() and target.stat().st_size == entry['bytes']:
            done.append({'file': target.relative_to(root).as_posix(), 'bytes': entry['bytes'], 'downloaded': False})
            continue
        url = f"https://github.com/{repository}/releases/download/{document['release']}/{name}"
        print(f"Downloading {name} ({entry['bytes'] / 1e6:.0f} MB)…", file=sys.stderr, flush=True)
        partial, digest = target.with_name(name + '.part'), hashlib.sha256()
        with fetch(request.Request(url, headers={'User-Agent': 'paper-evolve-contributor'}), timeout=60) as response, partial.open('wb') as out:
            while chunk := response.read(1 << 20):
                out.write(chunk); digest.update(chunk)
        if digest.hexdigest() != entry['sha256']:
            partial.unlink()
            raise ValueError(f'{name}: the download does not match community/embeddings.json. Pull the latest main and try again.')
        partial.replace(target)
        done.append({'file': target.relative_to(root).as_posix(), 'bytes': entry['bytes'], 'downloaded': True})
    return done


def layout(path):
    """Read a .npy header. -> (byte offset of the data, rows, dimensions, dtype string)"""
    with open(path, 'rb') as file:
        head = file.read(12)
        if head[:6] != b'\x93NUMPY':raise ValueError(f'{path} is not a .npy file.')
        size = struct.unpack('<H', head[8:10])[0] if head[6] == 1 else struct.unpack('<I', head[8:12])[0]
        start = 10 if head[6] == 1 else 12
        file.seek(start)
        header = ast.literal_eval(file.read(size).decode('latin-1'))
    return start + size, header['shape'][0], header['shape'][1], header['descr']


def nearest(seeds, count, root=ROOT):
    """The papers closest to any of the seed papers, by cosine similarity.

    -> [(paper ID, similarity to its closest seed, that seed's ID)], seeds first.
    A paper's score is its best similarity over the seeds, not its similarity to
    their average: seeds from two sub-areas then each bring their own
    neighbourhood instead of meeting in an empty middle.
    """
    name = have(root)
    if not name:raise ValueError('No embeddings here yet. Get them with: python3 paper_evolve.py embeddings get')
    path = folder(root) / name
    ids = C.read_json(folder(root) / 'ids.json')['ids']
    row = {identity: i for i, identity in enumerate(ids)}
    missing = [s for s in seeds if s not in row]
    if missing:raise ValueError(f'No embedding for {", ".join(missing)}: added to the collection after the vectors were published.')
    picked = [row[s] for s in seeds]
    if np:
        X = np.load(path, mmap_mode='r')  # (N, D)
        Q = X[picked].astype('f4'); Q /= np.linalg.norm(Q, axis=1, keepdims=True)  # (S, D)
        best, source = np.empty(len(ids), dtype='f4'), np.empty(len(ids), dtype=np.int64)
        for s in range(0, len(ids), 8192):
            block = X[s:s + 8192].astype('f4')  # (B, D)
            with np.errstate(all='ignore'):  # Accelerate raises spurious float warnings in matmul on Apple silicon
                similarity = (block @ Q.T) / np.linalg.norm(block, axis=1, keepdims=True)  # (B, S)
            best[s:s + 8192], source[s:s + 8192] = similarity.max(1), similarity.argmax(1)
        best[picked] = -2
        order = np.argsort(-best)[:count]
        found = [(int(i), float(best[i]), int(source[i])) for i in order]
    else:
        offset, rows, width, kind = layout(path)
        if kind != '|i1':raise ValueError(f'{name} needs numpy (pip install numpy). The small file works without it: python3 paper_evolve.py embeddings get')
        data = array('b')
        with open(path, 'rb') as file:
            file.seek(offset); data.frombytes(file.read())
        vector = lambda i: data[i * width:(i + 1) * width]
        dot = lambda a, b: sum(map(operator.mul, a, b))
        queries = [vector(i) for i in picked]
        # Every row had unit length before the shared int8 scaling, so the dot product alone ranks them;
        # the exact cosine is then worked out for the short list only.
        scored, seeded = [], set(picked)
        for i in range(rows):
            if i in seeded:continue
            v = vector(i)
            value, which = max((dot(q, v), k) for k, q in enumerate(queries))
            scored.append((value, i, which))
        scored.sort(reverse=True)
        cosine = lambda i, k: dot(queries[k], vector(i)) / (dot(queries[k], queries[k]) * dot(vector(i), vector(i))) ** .5
        found = sorted(((i, cosine(i, k), k) for _, i, k in scored[:count * 2]), key=lambda item: -item[1])[:count]
    return [(s, 1.0, None) for s in seeds] + [(ids[i], round(similarity, 4), seeds[k]) for i, similarity, k in found]


def info(root=ROOT):
    document, name = manifest(root), have(root)
    return {'model': document['model'], 'input': document['input'], 'papers': document['papers'],
            'downloaded': {f: (folder(root) / f).is_file() for f in document['files']},
            'used_for_suggestions': name, 'numpy': bool(np),
            'get': {'small (36 MB, no numpy needed)': 'python3 paper_evolve.py embeddings get',
                    'full (290 MB, exact, needs numpy)': 'python3 paper_evolve.py embeddings get --full'},
            'load_with_numpy': ["X = numpy.load('work/embeddings/voyage-4-large-2048.f16.npy').astype('float32')  # (papers, 2048), unit length",
                                "ids = json.load(open('work/embeddings/ids.json'))['ids']  # ids[i] is the paper of row i"],
            'then': 'Cluster however you like, write one paper ID per line to a file, and run: python3 paper_evolve.py cluster create --name "NAME" --by "YOUR NAME" --file ids.txt'}
