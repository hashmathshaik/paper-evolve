# 020: Agent-first contribution, clusters and credit

Date: 2026-12-03
Status: implemented locally

## Context

Contributors pay for this project in agent tokens. The route asked them to
clone, read two guides and chain five commands, gave no idea of the cost, and
could send two people to the same pack. `list` re-read every submission and
acceptance once per pack and did not finish in five minutes on the maintainer's
checkout. Topics were fixed by the clustering pipeline, so nobody could map a
set of papers they chose. There is still no backend.

## Decision

- `next` is the single entry point for an agent. It prepares one open pack
  (three pairs by default) and prints JSON with the pairs, a reading cost and
  the exact following commands. A project skill (`/connect`), a paragraph in
  AGENTS.md, `llms.txt` and one copyable prompt on the Contribute page all lead
  to it.
- Availability is computed in one pass over submissions and acceptances and
  cached per directory state. Packs whose published open tasks were not touched
  are not re-read. An unreadable submission no longer makes listing fail;
  validating submissions stays with `community_edges.py check`.
- Reading cost is an estimate of the sources only: prepared evidence at four
  characters a token, plus 15,400 tokens per full paper, the median of 54,881
  papers fetched so far. It is labelled as a floor.
- `run --budget-usd` is offered for Claude Code only, because it is the only
  agent whose spending the tool can read. It passes the remaining allowance to
  `--max-budget-usd` and stops starting packs once the reported total reaches
  the budget.
- Overlap uses the public list of open pull requests as the only shared record
  of work in flight. It is unauthenticated, limited to 40 pull requests a check
  and fails soft. It works at pack granularity, from submission filenames.
  `community/project.json` now names the public repository so a clone knows
  where to look; decision 017's rule against reading the Git remote stands.
- A cluster is one JSON file under `community/clusters/` listing 2 to 200 paper
  IDs with a name, description and curator. It carries no evidence. Pairs
  inside it are ranked by shared vocabulary and become ordinary proposal packs,
  so the existing validation and acceptance apply unchanged.
- The leaderboard counts accepted pair reviews per contributor name from
  `community/approved/`, with connections, decisions awaiting review and
  clusters alongside. It is generated at build time into
  `evolve/generated/contributors.json`.
- A standard-library MCP server over stdio wraps the same commands for agents
  with no shell. It is local, optional and never pushes.
- The paper embeddings (voyage-4-large, title and abstract, all 70,861 papers)
  are published as assets of the `embeddings-v1` GitHub release, because a
  290 MB file cannot go in the Git history. `community/embeddings.json` pins
  each file's size and SHA-256 and the download discards a mismatch. Two
  encodings: float16 at 2048 dimensions (same top 10 as float32 on 2,000
  random papers) and int8 at 512 dimensions, 36 MB (0.8183 top-10 overlap,
  0.9927 of the true top 10 inside its top 30). int8 lost nothing against
  float16 at equal dimension, and at 36 MB it beat float16 at 256 dimensions
  (0.7301), so it is the default download.
- `cluster suggest` uses the downloaded vectors when present: the papers with
  the highest cosine similarity to any seed, rather than to the seeds' mean,
  so seeds from two sub-areas each bring their own neighbourhood. The small
  file is searched in plain Python (about two seconds a seed); numpy is used
  when it happens to be installed and is required only for the 290 MB file.
  This keeps the contributor tool free of required dependencies.
- `scripts/pipeline/export_embeddings.py` regenerates the files and the
  manifest from the maintainer's Voyage cache. Papers added after an export
  have no vector until the next release.

## Not done

- Token spending is not recorded in submissions, so the leaderboard cannot
  rank by tokens given. That needs a submission format change.
- The MCP server was exercised from Codex CLI 0.162.1 (`suggest_cluster` and
  `list_open_work` over stdio), not from Claude Desktop. Codex refused every
  tool in a non-interactive run until the read-only ones carried
  `readOnlyHint`; the tools that write or download still need approval there.
- `run --budget-usd` was not exercised against a signed-in Claude Code.
- No route to contribute without cloning the repository.
- Names are matched as typed (case and spacing aside); there is no identity
  behind them.
