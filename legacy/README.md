# Legacy: the original Paper Atlas

These files built the first version of this project, a single-page map of the
paper collection. They are kept for reference and reproducibility; the live
site (`index.html`, `contribute.html`, `evolve/`) does not use them.

- `build_*.py`, `nav.py`: generators for the old map, table, analytics and blog pages.
- `*.html`: their generated output. `atlas.html` still holds the 2D map coordinates.
- `noise_baseline.py`, `vocab_coherence.py`, `cross_venue_analysis.py`,
  `report_cell_sizes.py`, `embed_specter2.py`, `spike_map.py`: clustering experiments.
- `future_work.md`: notes from that stage.

- `paper_atlas/`: the ingestion adapters, validation and evaluation code that built the original collection.
- `config/`: per-venue settings the adapters read (`anthology.toml`, `iclr.toml`, `icml.toml`, `neurips.toml`).
- `remote_jobs/`: self-contained GPU jobs (embedding, projection, clustering, labelling); see `remote_jobs/RUN.md`.
- `pyproject.toml`, `uv.lock`: the Python environment for all of the above.

Everything here is self-contained and runs from inside this folder, for example
`cd legacy && uv sync && uv run python build_frontend.py`. The scripts read and
write the ignored `legacy/data/` directory.
