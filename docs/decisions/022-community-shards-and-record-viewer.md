# 022: Community data in small files, and a page that shows any record

Date: 2026-12-05
Status: implemented locally

## Context

Accepted community connections reached the site through one generated file,
`evolve/generated/community.json`. At 7,864 connections it was 61.8 MB and
1.1 million lines. A visitor downloaded all of it (6.9 MB compressed) to open
any paper, GitHub warned about its size on every push, and it would have
passed GitHub's 100 MB limit after roughly 5,500 more connections.

The files behind a connection were also hard to read. An accepted record is a
JSON file named by a hash, in a folder of 7,864, and the site showed a
connection's quotes without any way to open the record they came from.

## Decision

**Split the site data by paper.** `scripts/community_edges.py` now writes
`evolve/generated/community/NNN.json`, 500 papers per file, the same split as
`evolve/generated/edges/`. Each file has one paper per line, so it stays small
and a Git diff shows which papers changed. `meta.json` lists the files that
exist. `evolve/neighbourhood.js` fetches the one file for the paper being
opened. The row format inside did not change.

| | Before | After |
|---|---|---|
| Files | 1 | 142 + `meta.json` |
| Size in the repository | 61.8 MB | 45.6 MB |
| Downloaded to open a paper, compressed | 6.9 MB | 34 KB typical, 158 KB largest |

The 142 files hold exactly the entries of the old file: the two were compared
as parsed JSON before the old file was removed.

**Add a record viewer.** `record.html` shows a task pack, a submission or an
accepted record as a page: both papers, the decision, what was retained and
what changed, each quote with its page and a link to the source, who
contributed and who reviewed. There are three ways in:

- drop a file on the page, choose one, or paste JSON. The file is read in the
  browser and is not uploaded;
- "View the full record" on every community connection on the site;
- a link of the form `record.html?id=<submission SHA-256>&task=<task id>`.

For each quote the viewer applies the validator's rule: the quote must appear
in the source text stored in the file, ignoring line breaks. This shows a
contributor a bad quote before they open a pull request. It does not check the
quote against the PDF; the source link is there for that.

The build now publishes `community/approved/` so that the viewer can fetch a
record from the site itself.

## Why

The viewer reads the same files the validator and an agent read, so there is
no second, friendlier copy that could drift from the record. Keeping the row
format meant the change to the site was limited to how it loads the data.

## Not done

- Every accepted connection is still stored as three files (task pack,
  submission, and an accepted record that embeds both). Replacing these with
  one readable record per connection, filed under the paper it builds on, is
  the next step and needs a migration of all existing records.
- `community/approved/` adds about 84 MB to the published site.
- Submissions waiting for review are not published, so they can be viewed by
  dropping the file, not by link.

## Revisit if

A single community shard grows past a few megabytes (the largest is 1.3 MB),
or the published site nears GitHub Pages' 1 GB limit.
