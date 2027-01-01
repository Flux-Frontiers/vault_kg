---
name: vaultkg
description: Expert knowledge for installing and using VaultKG (PyPI vault-kg, CLI vaultkg), a deterministic knowledge graph of an Obsidian-style Markdown vault in which every edge is a link the author wrote. Use this skill when the user asks about an Obsidian vault, wikilinks, backlinks, typed links (supports::, contradicts::, SUPPORTS, CONTRADICTS), tags, graph health, hubs, orphans, wanted pages or unresolved links; installing vault-kg or its extras; building or refreshing a vault graph (.vaultkg/, vaultkg build, --no-index, --full); the vaultkg CLI (build, add, analyze, stats, query, pack, links, snapshot save/list/diff, viz, quilt, viz3d, mcp); Looking Glass quilts of a vault; configuring .mcp.json for the vaultkg or vaultkg-mcp server; using its MCP tools (stats, query, pack, get_node, neighbors, note_links, analyze_vault, snapshot_list, snapshot_show, snapshot_diff); registering a vault with KGRAG; or troubleshooting VaultKG errors.
---

# VaultKG

VaultKG turns an Obsidian-style Markdown vault into a knowledge graph. Every
edge is a link the author wrote: a `[[wikilink]]`, a Markdown link, an embed,
a tag, or a typed link such as `supports:: [[X]]`. No language model extracts
entities or guesses relations, so the same vault always builds the same graph.
Embeddings only choose the entry points of a search; the rest follows links.

## When to use it

- **Use VaultKG first** for questions about a vault's structure: what links to
  a note, which claims a note supports or contradicts, which notes are hubs or
  orphans, and which pages are linked but not written.
- **Use `query` and `pack`** to find notes on a topic and read their text with
  vault paths and line spans, instead of text search followed by file reads.
- **Do not use it** to find relations the author did not write. VaultKG reads
  links and never infers them from prose. For prose with no links, use a
  document knowledge graph such as DocKG.

## Install

Install the command as a global tool. The plugin's MCP server runs the
globally installed `vaultkg`, so install it before you use the plugin:

```bash
uv tool install "vault-kg[semantic]"      # or: pipx install "vault-kg[semantic]"
```

VaultKG requires Python 3.12 or 3.13. Each extra adds one feature:

| Extra | Adds | Needed by |
|---|---|---|
| (none) | Graph build, analysis, links, snapshots, the MCP server | `build --no-index`, `analyze`, `stats`, `links`, `snapshot`, `mcp` |
| `semantic` | The embedding model and the sqlite-vec vector index | `build` without `--no-index`, `query`, `pack`, and the `query` and `pack` MCP tools |
| `ingest` | Converters for PDF and office formats | `add` on those formats |
| `viz` | The 2-D link graph renderer (pyvis) | `viz` |
| `viz3d` | The 3-D tree and Looking Glass quilts (PyVista, PyQt5, quiltwright) | `quilt`, `viz3d` |

- To add an extra to a global install, install the tool again with the extra
  in the list, for example `uv tool install "vault-kg[semantic,viz,viz3d]"`.
- To use VaultKG as a library, install it into your project instead:
  `pip install "vault-kg[semantic]"`. The import package is `vaultkg`
  (`from vaultkg import VaultKG`).
- The first build with embeddings downloads the model
  `BAAI/bge-small-en-v1.5`, about 130 MB.

## Build and refresh a vault

```bash
vaultkg build --vault /path/to/vault
```

`--vault` defaults to the current directory. `build` parses every `.md` file,
resolves every link, and embeds notes and sections for search. It writes to
`<vault>/.vaultkg/`:

| Path | Contents |
|---|---|
| `graph.sqlite` | Nodes and edges |
| `vectors.sqlite` | The vector index (builds without `--no-index` only) |
| `snapshots/` | Metric snapshots from `vaultkg snapshot save` |
| `config.yaml` | Optional build settings that you write: `exclude` and `raw_dir` |

The graph does not update itself. After you edit the vault, run `build` again.
Each build rebuilds the whole graph from the notes on disk, then embeds only
the notes and sections whose text changed. The first build embeds everything.

- **To build without the `semantic` extra, pass `--no-index`.** This builds
  the graph only. It also removes an existing vector index, because that index
  no longer matches the graph. `query` and `pack` then fail until you run a
  build without `--no-index`.
- **To embed every note again, pass `--full`.**
- **Keep the default `--wipe`.** `--no-wipe` never removes nodes, so deleted
  and renamed notes stay in the graph.
- **To skip folders on every build, list them in `.vaultkg/config.yaml`.**
  `--exclude PATTERN` (repeatable; a folder name or a glob on the
  vault-relative path) adds to that list for one build and is not remembered.
  VaultKG does not read `.gitignore`. Dot-folders, `node_modules` and
  `__pycache__` are always skipped.

```yaml
exclude:
  - templates
  - _inbox
raw_dir: RAW    # where `vaultkg add` writes sources (the default)
```

If the vault is a git repository, ignore `.vaultkg/*.sqlite` and
`.vaultkg/*.sqlite-*`, and keep `snapshots/` in version control.

## What the graph holds

| Node kind | Id | From |
|---|---|---|
| `note` | `note:wiki/Retrieval.md` | Every `.md` file |
| `heading` | `heading:wiki/Retrieval.md#failure-modes` | Every ATX heading, as a section with its line span |
| `tag` | `tag:ml/retrieval` | `#tag` and frontmatter `tags:`; nested tags chain (`tag:ml` contains `tag:ml/retrieval`) |
| `attachment` | `attachment:assets/diagram.png` | An embedded or linked file that is not Markdown |
| `symbol` | `missing:<target>` | A link target that no file answers to |

| Relation | From |
|---|---|
| `LINKS_TO` | `[[Page]]`, `[[Page\|alias]]`, `[text](page.md)` |
| `EMBEDS` | `![[Page]]`, `![[image.png]]` |
| `CONTAINS` | note -> heading -> subheading, tag -> nested tag |
| `TAGGED` | note -> tag |
| typed | An inline field or a frontmatter key that holds wikilinks or Open Knowledge Format paths; see [Write and read typed links](#write-and-read-typed-links) |

- A repeated heading in one note gets a numbered id: `#notes`, then `#notes~2`.
- Wikilinks resolve as in Obsidian, in this order: the exact vault path, a
  path relative to the linking note, the file name (same folder first, then
  the shortest path), then a frontmatter `aliases` entry. `[[Page#Heading]]`
  points at the heading. A Markdown link is a path and never resolves by name.
- Links inside fenced code, inline code and `%% comments %%` are ignored.
- Only notes and headings are embedded. Search reaches tags and attachments
  through links, and never returns `missing:` targets.
- Frontmatter `date` becomes `occurred_start` and `created` becomes
  `recorded_at` in a note's metadata.

**To name a node** in a command or a tool call, pass a node id or a note's
vault path: `wiki/Retrieval`, `wiki/Retrieval.md` and `note:wiki/Retrieval.md`
name the same note. A value without an id prefix is always read as a note
path, so name headings, tags, attachments and missing targets by full id.

## CLI reference

Every command except `mcp` takes `--vault DIRECTORY`. `mcp` takes `--repo`.

| Command | Purpose | Options that matter |
|---|---|---|
| `vaultkg build` | Parse the vault into a graph and a vector index | `--exclude PATTERN`, `--no-index`, `--full`, `--wipe/--no-wipe` (default `--wipe`) |
| `vaultkg add PATH...` | Convert sources (PDF, office, LaTeX, HTML, Markdown, text) into `<raw_dir>/<kind>/<slug>.md` with provenance frontmatter. Does not change the graph | `--kind KIND` (required; a lowercase hyphenated slug), `--prefix TEXT`, `--no-copy` |
| `vaultkg analyze` | Print the graph-health report as Markdown | `--json` for the figures as JSON |
| `vaultkg stats` | Print node and edge counts as JSON | |
| `vaultkg query Q` | Semantic search, then expansion along links. Prints `score  hop  kind  id` | `-k` seeds (1-100, default 8), `--hop` (0-5, default 1), `--json` |
| `vaultkg pack Q` | The same search, printed as Markdown with each note's or section's text | `-k`, `--hop` |
| `vaultkg links NODE` | A node's outgoing links | `--in` for backlinks, `--rel REL`, `--limit` (1-500, default 50) |
| `vaultkg snapshot save [KEY]` | Record the current figures; KEY defaults to a UTC timestamp | `--force` |
| `vaultkg snapshot list` | List snapshots, newest first | |
| `vaultkg snapshot diff A B` | Compare two snapshots, as JSON | |
| `vaultkg viz [ROOT]` | Write the link graph as one interactive HTML page | `-o FILE` (default `<vault name>_links.html`), `--hops` (0-5, default 1), `--max-nodes` (2-5000, default 200), `--headings`, `--edge-labels` |
| `vaultkg quilt` | Grow the vault as a 3-D tree and render a Looking Glass quilt | `--preset` (default `16-landscape`), `-o DIR` (default `renders`), `--group-by auto\|folder\|tag`, `--color-by group\|tag\|links`, `--size-by links\|none`, `--tip-radius`, `--leaf-size`, `--zoom`, `--fov`, `--cast`, `--schematic` |
| `vaultkg viz3d` | Open the 3-D tree in an interactive window | `--group-by`, `--color-by`, `--size-by`, `--preset`, `--width`, `--height`, `--schematic` |
| `vaultkg mcp` | Serve one built vault over MCP | `--repo DIR`, `--db`, `--vectors`, `--model`, `--transport stdio\|streamable-http`, `--host`, `--port`, `--manifest` |
| `vaultkg --version` | Print the installed version | |

There is no `snapshot show` command. To read one snapshot in full, use the
`snapshot_show` MCP tool or open its JSON file under `.vaultkg/snapshots/`.

## MCP server

`vaultkg mcp` serves one built vault. `vaultkg-mcp` is the same command under
its older name, and also accepts `--vault` for `--repo`. The server does not
build the vault. It starts in any folder, and each tool call returns a
`no graph` error until the graph exists, so run `vaultkg build` first. To
serve a vault without the plugin, add the server
to the client's `.mcp.json`:

```json
{"mcpServers": {"vaultkg": {"command": "vaultkg", "args": ["mcp", "--repo", "/path/to/vault"]}}}
```

Under the plugin, each tool is named `mcp__plugin_vaultkg_vaultkg__<tool>`,
and the server serves the vault in the project that Claude Code is opened in.
If that project has no built graph, the server still starts, each tool call
returns the `no graph` error, and nothing is created in the project.

To query one vault from every project, set `VAULTKG_REPO` to its absolute
path in the `env` block of `~/.claude/settings.json` and restart Claude Code.
A project's own built vault answers first; the default vault answers in
every project that has none.

```json
{"env": {"VAULTKG_REPO": "/path/to/vault"}}
```

| Tool | Use it to |
|---|---|
| `stats()` | Get counts by node kind and relation, plus `notes`, `headings`, `tags` and `unresolved`. Never loads the model; make it the first call |
| `query(q, k, hop, max_nodes, rels, min_score)` | Find notes and sections on a topic: ranked nodes with scores, and the edges among them |
| `pack(q, k, hop, context, max_lines, max_nodes, rels)` | Read the text of the same hits as Markdown, with vault paths and line spans |
| `get_node(node_id)` | Read one node's metadata: title, tags, aliases, dates |
| `neighbors(node_id, rels, direction, limit)` | Get a node's edges and the nodes at their far ends. `rels` is a list; `direction` is `out`, `in` or `both` (default) |
| `note_links(node_id, direction, rel, limit)` | List outgoing links, or backlinks with `direction="in"`. `rel` is one relation |
| `analyze_vault()` | Get the graph-health report as Markdown |
| `snapshot_list(limit)` | List saved snapshots, newest first (default 10) |
| `snapshot_show(key)` | Read one snapshot; `key="latest"` (default) for the newest |
| `snapshot_diff(key_a, key_b)` | Get the change between two snapshots (B minus A) |

See `references/tools.md` for every MCP tool and its parameters, generated from the server.

- `query` and `pack` default to `k=8`, `hop=1` and every relation present in
  the graph. `max_nodes` defaults to 25 for `query` and 15 for `pack`.
  `hop=0` returns the semantic hits only.
- `note_links` takes `direction` as `out` (default) or `in`; `both` is
  rejected. Each row has `rel`, `node`, `kind`, `name`, `evidence` (source
  line numbers and link aliases) and `via`, the node the link lands on. For a
  note's backlinks, `via` can be one of the note's sections.
- The server has no tool that builds the graph or saves a snapshot. Use the
  CLI for both.
- Out-of-range arguments are rejected with a message that names the range,
  never clamped: `k` 1-100, `hop` 0-5, `max_nodes` and `limit` 1-500, `q`
  1-2000 characters, `node_id` 1-500 characters. A snapshot key is a tag or a
  timestamp (letters, digits and `._:+-`), never a path.

## Workflows

### Orient and check graph health

1. Call `stats()` for the size of the vault and the relations it uses.
2. Call `analyze_vault()` for the graph-health report: hubs (the most linked
   notes), bridges (notes whose removal splits the graph), wanted pages (link
   targets with no note), orphans (notes with no links in or out), islands
   (linked groups cut off from the largest one), typed links, tags, ambiguous
   links and frontmatter that failed to parse.

From the CLI, run `vaultkg stats`, then `vaultkg analyze`. For the figures as
JSON, run `vaultkg analyze --json`.

### Find notes on a topic

1. Call `query("why long contexts fail")` to get ranked node ids. In CLI
   output, `hop0` rows are semantic hits and `hop1` rows are reached from them
   by one link.
2. Call `pack(...)` with the same question to read the text.
3. To follow only some relations, pass `rels`, for example
   `rels=["SUPPORTS", "CONTRADICTS"]`.

### List backlinks

Call `note_links("wiki/Retrieval", direction="in")`, or run:

```bash
vaultkg links --vault /path/to/vault --in wiki/Retrieval
```

A note's backlinks include links to any of its sections. The CLI marks those
rows with the section, for example `(#failure-modes)`.

### Write and read typed links

A typed link is a link with a key. The key becomes the relation: it is
upper-cased, and each run of characters other than letters and digits becomes
`_`, so `supports::` is `SUPPORTS` and `part-of::` is `PART_OF`. Any key works.

Write a typed link in one of these forms, then run `vaultkg build`:

```markdown
---
contradicts: ["[[Long Context]]"]
---
- supports:: [[Search]]
The claim holds (extends:: [[Search#Ranking]]) in most cases.
```

- An inline field without brackets must start the line, or follow a list
  marker or a `>` quote marker. In the middle of a sentence, wrap it in
  `( )` or `[ ]`.
- These frontmatter keys describe the note and are never read as links:
  `aliases`, `alias`, `tags`, `tag`, `title`, `type`, `cssclasses`,
  `cssclass`, `publish`.
- Open Knowledge Format (OKF) vaults, such as those Google's Knowledge
  Compiler writes, use paths: `x-kc-extends: ["/wiki/Search.md"]` is
  `EXTENDS` and `superseded_by: "/wiki/New.md"` is `SUPERSEDED_BY`. Paths are
  read under any `x-kc-` key, and under `superseded_by`, `supersedes`,
  `extends`, `contradicts`, `corroborates` and `complements`.

`query` and `pack` rank a note with `status: deprecated` lower
(`relevance.status_factor`) and put the note that supersedes it in its place
(`relevance.replaces`). Other statuses are recorded and do not affect ranking.

To read them, call `note_links("wiki/Retrieval", rel="SUPPORTS")` or run
`vaultkg links wiki/Retrieval --rel supports`. The filter ignores case but not
punctuation: pass `part_of`, not `part-of`. `analyze` counts typed links per
relation and lists every `CONTRADICTS` pair.

### Track the vault over time

```bash
vaultkg snapshot save --vault /path/to/vault v1
vaultkg build --vault /path/to/vault            # after you edit notes
vaultkg snapshot save --vault /path/to/vault v2
vaultkg snapshot diff --vault /path/to/vault v1 v2
```

If the figures have not changed since the newest snapshot, `save` renames that
snapshot to the new key instead of adding one, and the old key no longer
exists. To keep both, pass `--force`. From MCP, use `snapshot_list`,
`snapshot_show` and `snapshot_diff`.

### Add source documents

`vaultkg add` converts each file to Markdown under the vault's sources folder
and never changes the graph, so build afterward:

```bash
vaultkg add --vault /path/to/vault --kind documents /path/to/paper.pdf
vaultkg build --vault /path/to/vault
```

A different file under a taken name is a `collision`; run it again with
`--prefix`. `add` exits 1 on any `collision` or `failed` file. PDF and office
formats need the `ingest` extra; `.tex` and `.html` need the `pandoc` binary.

### See the vault

- **Link graph.** `vaultkg viz` writes one HTML page that opens from disk.
  With a ROOT node, it draws everything within `--hops` links of that node.
  Without one, it draws the most connected `--max-nodes` nodes.
- **3-D tree.** `vaultkg quilt` renders the vault as a tree (the vault is the
  trunk, folders are limbs, notes are leaves) and writes a Looking Glass quilt
  PNG to `renders/`. `--cast` sends it to a running Looking Glass Bridge; if
  the cast fails, the quilt is still written. `--schematic` draws straight
  lines and is fast at any size. `vaultkg viz3d` opens the same tree in a
  desktop window, so run it only where a display is available.

### Register the vault with KGRAG

KGRAG federates a vault as kind `vault`. Install `vault-kg` in the same
environment as `kg-rag` (`pip install "kg-rag[vault]"` installs both), build
the vault, then run `kgrag register my-vault vault /path/to/vault`. To
register every directory with a `.vaultkg/` store, run
`kgrag scan --auto-register`.

## Troubleshooting

The missing-extra messages name a `pip install` line. For a global tool,
install the tool again with the extra added, as in [Install](#install).

| Message or symptom | Fix |
|---|---|
| CLI: ``no graph at <path>; run `vaultkg build` first`` (also shown for a graph with no nodes) | Run `vaultkg build --vault <vault>`. Check that `--vault` is the vault root |
| MCP tool error: `vaultkg: no graph at <path>. Build it before serving it, or point --repo/--db at the built one.` | Build the vault and call again; no reconnect is needed. Or correct `--repo`, or set `VAULTKG_REPO` to a built vault |
| CLI: ``no vector index; run `vaultkg build` without --no-index first`` | Run `vaultkg build` without `--no-index` |
| MCP `query` or `pack`: `Vector store not found: <path>. Nothing has written it ...` | The same cause and fix. The other tools keep working |
| `the vector index needs the semantic extra (missing ...); pip install "vault-kg[semantic]", or pass --no-index` | Install the `semantic` extra, or build with `--no-index` |
| `query and pack need the semantic extra (<module> is not installed): pip install "vault-kg[semantic]"` | Install the `semantic` extra, then build without `--no-index` |
| `viz needs pyvis. Install with:  pip install "vault-kg[viz]"` | Install the `viz` extra |
| `quilt needs pyvista and quiltwright. ...` or `viz3d needs PyQt5 and pyvistaqt. ...` | Install the `viz3d` extra |
| `add` reports `failed` with `... is not installed; install the ingest extra: ...` | Install the `ingest` extra: `vault-kg[ingest]` |
| MCP: `k must be between 1 and 100, got 500` (also `hop`, `max_nodes`, `limit`). CLI: `Invalid value for '-k': 500 is not in the range 1<=x<=100.` | Pass a value inside the range |
| `direction must be 'out' or 'in', got 'both'` | `note_links` takes one direction. For both, use `neighbors` |
| `no node with id '...'` from `get_node` or `neighbors` | Find the id with `query`. Name headings and tags by full id |
| `links` or `note_links` returns nothing, with no error | The node has no such links, or it does not exist. Confirm it with `get_node` |
| `invalid snapshot key '...': expected a tag or timestamp` | Pass a key from `snapshot_list`, not a path |
| `snapshot_show` returns `null`, or `One or both snapshots not found` | The key does not exist. An unchanged `snapshot save` renames the newest snapshot; list the keys again |
| `Error: No such option '--vault'` on `vaultkg mcp` | Use `--repo`. Only `vaultkg-mcp` accepts `--vault` |
| `unknown quilt preset '...'. Choose from: ...` | Pass one of the presets that the message lists |
| `Cast failed (is Looking Glass Bridge running?): ...` | Start Looking Glass Bridge and cast again. The quilt file is already written |
| `<vault>/.vaultkg/config.yaml: unknown keys [...]; allowed: ['exclude', 'raw_dir']` | Remove the other keys from `config.yaml` |
| Deleted or renamed notes still appear | Build again without `--no-wipe` |
| A private folder was indexed | List it under `exclude` in `.vaultkg/config.yaml` and build again |

For the full reference, see the
[VaultKG documentation](https://flux-frontiers.github.io/vault_kg/).
