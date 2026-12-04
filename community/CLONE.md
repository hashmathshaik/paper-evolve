# Contribute from a repository clone

The GitHub Pages site serves the app and prepared paper packs. Contributions
arrive through GitHub pull requests. Both the agent and API routes work directly
from a clone; downloading a kit is optional.

## Fork and clone

Open the Paper Evolve repository linked on the contribution page and fork it
into your GitHub account. Copy your fork's clone URL, then run:

```sh
git clone YOUR_FORK_URL paper-evolve
cd paper-evolve
python paper_evolve.py list
python paper_evolve.py start --pack PACK_ID --name "Your name" \
  --tool "Actual Claude Code or Codex / model version"
```

Replace the placeholders with your fork URL, selected pack ID and contributor
details. Python 3.10+ is enough. No embedding downloads, private caches, package
installation or API key are needed for agent contributions. `origin` should
point to your fork. Use your existing agent account.

Open the cloned repository in Claude Code or Codex and give it this prompt:

> Read AGENTS.md and community/CLONE.md. Work on pack PACK_ID using the prepared
> workspace's PROMPT.md. Fill submission.json using exact source quotes; abstain
> when full-paper research still leaves insufficient evidence. Use fetch/cite
> from community/RESEARCH.md to download papers and attach new page excerpts.
> Run the check and prepare a pull request with
> `python paper_evolve.py pr --workspace work/contributions/PACK_ID`. Keep the
> frozen tasks unchanged. Do not approve your output, run API requests, push or
> open a pull request without my instruction.

For API inference, start with `--method api --tool "Your API model"` and follow
[API.md](API.md). The same clone, task packs and submission workflow apply.

## Let your agent pick the work

The shortest route. Open the clone in Claude Code or Codex and say "contribute
a few connections to Paper Evolve". In Claude Code you can also type
`/connect`. The agent runs:

```sh
python paper_evolve.py next --name "Your name" --tool "Actual agent / model"
```

`next` prepares one open pack and prints JSON: the pairs it took, the reading
cost in tokens, whether an open pull request already covers the pack, and the
exact commands to run next. `--topic WORDS` narrows it to an area, `--tasks N`
sets how many pairs to take (default 3), and `--offline` skips the look at open
pull requests.

The reading cost counts the sources only: the prepared evidence, and that plus
both full papers at a median of about 15,400 tokens each. Your agent's own
turns come on top, so treat it as a floor.

## Your own cluster

A cluster is a set of papers you picked to map together. It adds no papers and
no connections; it gives your agent a bounded place to look.

```sh
python paper_evolve.py find "words from a title"
python paper_evolve.py cluster create --name "Model editing" --by "Your name" \
  --paper "Locating and Editing Factual Associations in GPT" --paper "Mass-Editing Memory in a Transformer"
python paper_evolve.py cluster show --cluster model-editing
python paper_evolve.py next --cluster model-editing --name "Your name" --tool "Actual agent / model"
```

A cluster holds 2 to 200 papers from the collection. `show` ranks its
earlier-to-later pairs by shared vocabulary so the likeliest links are reviewed
first; that ranking only orders the work and is never evidence. `create` writes
`community/clusters/ID.json` and prints the Git steps for its own pull request.
Merged clusters appear on the site's clusters page.

### Start from one paper

You do not need to know every paper in your area. Name one or two and let the
tool find the rest:

```sh
python paper_evolve.py embeddings get
python paper_evolve.py cluster suggest --paper "Locating and Editing Factual Associations in GPT" --grow 30
python paper_evolve.py cluster create --name "Model editing" --by "Your name" \
  --paper "Locating and Editing Factual Associations in GPT" --grow 30
```

`embeddings get` downloads a 36 MB file of paper embeddings into the ignored
`work/embeddings/` folder and checks it against the SHA-256 pinned in
`community/embeddings.json`. With it, `suggest` returns the papers closest to
any paper you named, out of the whole collection, in about two seconds and with
nothing to install. Without it, `suggest` still works from the five neighbours
published for each paper. Look the list over, drop what does not belong, then
`create`.

### Cluster it your own way

The embeddings are ordinary `.npy` files on the repository's
[embeddings-v1 release](https://github.com/hashmathshaik/paper-evolve/releases/tag/embeddings-v1):
`voyage-4-large` vectors of each paper's title and abstract, unit length, one
row per paper.

| File | Shape | Size |
| --- | --- | --- |
| `voyage-4-large-512.i8.npy` | papers × 512, int8 | 36 MB |
| `voyage-4-large-2048.f16.npy` | papers × 2048, float16 | 290 MB |
| `ids.json` | the paper ID of each row | 2 MB |

```sh
python paper_evolve.py embeddings get --full
```

```python
import json, numpy as np
X = np.load('work/embeddings/voyage-4-large-2048.f16.npy').astype('float32')  # (papers, 2048)
ids = json.load(open('work/embeddings/ids.json'))['ids']                      # ids[i] is the paper of row i
```

Run k-means, HDBSCAN or anything else over `X`, write the paper IDs of one
group to a text file, one per line, and turn it into a cluster:

```sh
python paper_evolve.py cluster create --name "My group" --by "Your name" --file ids.txt
```

The small file keeps the first 512 dimensions as int8. On 2,000 random papers
it agrees with the full vectors on 82% of the ten nearest papers, and 99% of
the true ten are inside its top 30. The float16 file returns the same ten as
the original float32 vectors. Closeness says two papers are about nearby
things; it is never evidence of a connection.

## Agents without a terminal

Claude Desktop and other chat apps cannot run commands. Point them at the local
MCP server in your clone instead. It offers the same actions as tools, runs
only on your machine and never pushes.

```sh
claude mcp add paper-evolve -- python3 /path/to/paper-evolve/scripts/mcp_server.py
codex mcp add paper-evolve -- python3 /path/to/paper-evolve/scripts/mcp_server.py
```

For Claude Desktop, add the same command under `mcpServers` in its
configuration file. The tools that only read (search, list, read a paper,
suggest a cluster, validate) are marked read-only, so a client can run them
without asking you each time; the ones that write to your clone or download
something are not.

## One command with Claude Code or Codex

If the `claude` or `codex` command line tool is installed and signed in, `run`
does the steps above for you: it prepares the workspace, has the agent review
each pair, validates the result and exports the submission.

```sh
python paper_evolve.py run --pack PACK_ID --name "Your name" --agent claude
python paper_evolve.py run --count 3 --topic "reinforcement" --name "Your name" --agent codex
```

`--pack` can be repeated; `--count N` takes the next N packs that still have open
tasks. Rerun the same command to resume after an interruption. The agent uses
your own account; no API key is read. It works inside the ignored workspace and
may only edit files there and run this tool's `fetch`, `cite` and `check`
commands (Claude Code by an allow-list, Codex by its workspace sandbox with
network access for paper downloads). `run` never commits, pushes or opens a
pull request: it prints the Git commands for you to run. Add `--model NAME` to
choose the agent's model, or `--agent-command 'tool {prompt}'` for another
agent CLI.

## Choose your own pair

To propose a connection that is not in a prepared pack, pick any two papers in
the collection. The earlier paper must come from an earlier year.

```sh
python paper_evolve.py find "words from the title"
python paper_evolve.py propose --earlier "Earlier paper title, URL or ID" \
  --later "Later paper title, URL or ID"
python paper_evolve.py run --earlier "..." --later "..." --name "Your name"
```

`propose` writes a one-task pack to `community/tasks/proposal-….json`, built only
from the public corpus record and abstracts. It has no prepared passages, so a
positive connection needs excerpts you register from both full papers with
`fetch` and `cite`. Commit that pack together with your submission; the `pr` and
`run` commands stage both. Validation rebuilds the pack from the corpus and
rejects it if any title, year, abstract or source URL was changed.

To pick particular pairs from a prepared pack instead, list them and name the
ones you want:

```sh
python paper_evolve.py list --pack PACK_ID
python paper_evolve.py start --pack PACK_ID --task TASK_ID --name "Your name" \
  --tool "Actual agent / model version"
```

## Validate and prepare your pull request

```sh
python paper_evolve.py check --workspace work/contributions/PACK_ID
python paper_evolve.py pr --workspace work/contributions/PACK_ID
```

The `pr` command exports one validated JSON file into `community/submissions/`
and writes `GIT_STEPS.md` and `PULL_REQUEST.md` inside the ignored workspace.
It prints an exact branch name and commands that stage only that submission.
It does not switch branches, commit, push, contact GitHub, or open a pull request.
Run the generated Git steps when you are ready, then open a pull request from
your fork to Paper Evolve using the prepared description.

Only commit the submission JSON, plus the `proposal-…` pack when you proposed
the pair yourself. `work/`, `.env` and API ledgers remain local.
Each task has a fixed identity and initial evidence fingerprint. Additional
research excerpts attach separately with document/page provenance; see
[RESEARCH.md](RESEARCH.md). After updating your
clone, the CLI reads committed submissions and approvals so an older catalog
cannot offer tasks that have already been submitted. Unmerged work is not a
live reservation; check current pull requests before choosing a pack.

## What happens on GitHub

Pull-request CI validates the submission, exact quotes, identities and duplicate
task versions. A maintainer checks the interpretation and separately records
acceptance. A submission merge alone does not accept its edges. Once an
acceptance is merged, the Pages workflow rebuilds the static graph and updates
the public contribution catalog. No browser upload endpoint or always-on
backend is required. You can also export a submission and upload that JSON
through GitHub in your fork before opening a pull request.

## Publishing this project's links

The Pages workflow supplies its repository identity at build time. Custom
hosting can set `community/project.json` to `{"repository":"OWNER/REPO"}` or
set `PAPER_EVOLVE_REPOSITORY=OWNER/REPO` for the build. Never put credentials
there. Repository links are not inferred from an inherited Git remote.
