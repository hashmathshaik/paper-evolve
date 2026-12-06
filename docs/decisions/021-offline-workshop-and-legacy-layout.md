# 021: One offline workshop, one online repository

Date: 2026-12-05
Status: implemented locally

## Context

The project had grown in three places at once: a first copy generated in a
Codex workspace, a second checkout edited with Claude Code, and a backup on a
USB stick. The 54 GB paper store existed three times and the internal disk was
full. Inside the checkout, the maintainer's scratch folder `work/` held about
4,500 loose files next to the data folders, and the code of the first version
(Paper Atlas) sat at the repository root beside the live site.

## Decision

The project has two halves and the folders say which is which.

- **Online** is the tracked repository: the static site, `community/`, the
  contributor tool in `scripts/`, tests and docs. It is what GitHub and GitHub
  Pages show.
- **Offline** is `work/`, ignored by Git and kept on one disk only. It holds
  everything that was downloaded or computed and is expensive to redo.

`work/` now contains folders only (plus one log the pipeline writes there):

| Folder | Holds |
|---|---|
| `evidence/`, `pdfcache/`, `textstore/` | Downloaded PDFs and extracted text, keyed by the SHA-256 of the paper's source URL. |
| `abstracts/`, `openalex/`, `full-collection/`, `mirror-recovery/`, `recover_more/` | Building and repairing the collection. |
| `voyage/`, `embeddings/`, `edges/`, `relation-review/`, `pipeline/` | Vectors, computed edges and pipeline state. |
| `contributions/` | One workspace per paper pair, made by `paper_evolve.py`. |
| `reading/` | The reading lane: tools at the top, then `briefs/`, `batches/` (pair lists), `prep/` (import output), `views/`, `exports/`, `reports/`, `logs/`, `state/`, `mining/`. |
| `build-tree/` | Git worktree used by the accept-and-build pass. |
| `archive/` | Finished one-off scripts, earlier trials and the first version's Git history. Nothing in it is used by a running script. |

Names that the tracked scripts already use (`work/evidence`, `work/voyage`,
`work/contributions` and so on) did not change, so the pipeline and the
contributor tool needed no edits. Only the reading lane moved, and its scripts
and briefs were rewritten to the new paths. `work/archive/reorganize-2026-12-05.tsv`
lists every move as old path, new path.

The first version's code moved under `legacy/`: `paper_atlas/`, `remote_jobs/`,
the four per-venue `config/*.toml` files, `pyproject.toml` and `uv.lock`. It is
now self-contained and runs from inside that folder. `config/voyage.json`
stays at the root because the live embedding scripts read it.

Readers run on whichever agent is cheapest for the maintainer. They work only
on batches that are already downloaded and prepared, so no paper is fetched
twice. Separately, an agent can be pointed at a fresh clone to act as an
outside contributor and exercise the public route.

## Why

Nothing was deleted: the point was to stop redoing work, and the downloaded
papers, mined pairs and reader output are the expensive part. Keeping the
folder names the tracked code uses kept the change to the live site at zero.

## Not done

- The first version's scripts were moved, not run: they need the old `data/`
  directory and a Python 3.13 environment that this machine does not have.
- The older reading-lane scripts for finished lanes (`mine.py`, `dry.py`,
  `gen2.py`, `gen_fast.py`, `gen_slow.py`, `resolve_*.py`, `cite_mine*.py`,
  `fetch_text.py`, `feat*.py`, `view.py`, `view3.py`, `view4.py`) had their
  paths rewritten and compile, but were not run again.
- The one-off scripts in `work/archive/one-off-scripts/` keep their old paths.

## Revisit if

The reading lane's file-per-batch state outgrows flat folders, or a second
maintainer needs the offline half, which would call for a documented way to
move `work/` between machines.
