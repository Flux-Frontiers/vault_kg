# Install and build a vault

**Requirements:** Python >= 3.12, < 3.14

## Install

`vaultkg` is a tool: install it once, with every extra, and run it against any
vault from any directory. The [Claude Code plugin](#claude-code-plugin) runs
this copy.

```bash
uv tool install 'vault-kg[semantic,viz,viz3d,ingest]'    # or: pipx install 'vault-kg[semantic,viz,viz3d,ingest]'
```

`pip install` is for library use, when you import VaultKG in your own project:

```bash
pip install "vault-kg[semantic]"
```

To install less, name only the extras you need:

| Extra | Adds | Needed by |
|---|---|---|
| (none) | Graph build, analysis, links, snapshots, the MCP server | everything not listed below |
| `semantic` | PyTorch, sentence-transformers and the sqlite-vec index | a full `build`, `query`, `pack`, and the `query` / `pack` MCP tools |
| `viz` | pyvis, through `kgmodule-utils[viz]` | `vaultkg viz` |
| `viz3d` | PyVista, PyQt5, pyvistaqt and quiltwright | `vaultkg quilt`, `vaultkg viz3d` |
| `ingest` | The PDF and office-format converters | `vaultkg add` on those formats |

The first full build downloads the embedding model, `BAAI/bge-small-en-v1.5`,
about 130 MB. A command that needs a missing extra stops and names the
`pip install` line.

To work on VaultKG itself, install from a clone:

```bash
git clone https://github.com/Flux-Frontiers/vault_kg.git
cd vault_kg
poetry install --with dev --all-extras
```

## Claude Code plugin

In Claude Code, the `vaultkg` plugin starts the MCP server for the open
project and adds the `vaultkg` skill. You do not edit `.mcp.json`.

1. Install the tool globally, as above. The plugin runs that copy and never
   installs Python.

2. Add the fleet marketplace and install the plugin:

    ```
    /plugin marketplace add Flux-Frontiers/KGRAG
    /plugin install vaultkg@flux-frontiers
    ```

3. In `/plugin`, turn on auto-update for the `flux-frontiers` marketplace to
   get each release.

4. [Build the vault](#build-a-vault), then open Claude Code in the vault's
   root folder.

The plugin serves the vault in the project that Claude Code is opened in.
Under the plugin, each tool is named `mcp__plugin_vaultkg_vaultkg__<tool>`,
for example `mcp__plugin_vaultkg_vaultkg__query`. Every tool and its
parameters are listed in
[`plugin/skills/vaultkg/references/tools.md`](https://github.com/Flux-Frontiers/vault_kg/blob/main/plugin/skills/vaultkg/references/tools.md),
which is generated from the server. To serve a vault that is not the open
project, see [MCP server](mcp.md#claude-code-plugin).

## Build a vault

```bash
vaultkg build --vault ~/brain --exclude templates
```

`build` parses every note, resolves every link, and embeds notes and
sections for search. On the seven-note vault used in these pages it prints:

```text
nodes       : 22  {'attachment': 1, 'heading': 8, 'note': 7, 'symbol': 2, 'tag': 4}
edges       : 25  {'CONTAINS': 9, 'CONTRADICTS': 1, 'EMBEDS': 1, 'EXTENDS': 1, 'LINKS_TO': 9, 'SUPPORTS': 1, 'TAGGED': 3}
indexed     : 15 vectors  dim=384
```

`symbol` nodes are link targets no note answers to; see
[What the graph holds](graph.md).

- `--no-index` builds the graph without embeddings. `analyze`, `stats`,
  `links`, `snapshot` and the views work without them; `query` and `pack` do
  not.
- `--exclude PATTERN` (repeatable) skips folders such as `templates` or
  `raw`, by name or by glob on the vault-relative path. Dot-folders
  (`.obsidian/`, `.trash/`, `.vaultkg/`) are always skipped.

## Search it

```bash
vaultkg query --vault ~/brain "why do long contexts fail" -k 3
```

```text
0.779  hop0  heading  heading:wiki/concepts/Retrieval.md#failure-modes
0.750  hop0  heading  heading:wiki/concepts/Retrieval.md#retrieval-augmented-generation
0.727  hop0  note     note:wiki/concepts/Retrieval.md
0.779  hop1  note     note:wiki/concepts/Search.md
0.727  hop1  note     note:wiki/sources/Lost in the Middle.md
...
```

The `hop0` rows are the semantic hits; the `hop1` rows are reached from them
by one link. `vaultkg pack` runs the same search and prints each note's or
section's text as Markdown, ready to hand to a model.

A note can be named by its node id (`note:wiki/Retrieval.md`) or by its vault
path, with or without `.md`. `--vault` defaults to the current directory.

## Keep the graph current

`build` rebuilds the whole graph from the notes on disk, then re-embeds only
the notes and sections whose text changed, so a rebuild after a small edit
is quick. The first build of a vault embeds everything once. `--full`
re-embeds every note. Run `build` again after you edit the vault.

- **Store excludes in the vault.** List them in `.vaultkg/config.yaml`, and
  every build uses them: the CLI, the MCP server and the KGRAG adapter alike.
  `--exclude` adds to that list for one build. Excludes passed only on the
  command line aren't remembered, and VaultKG doesn't read `.gitignore`, so a
  private working folder must be listed here or it is indexed.

  ```yaml
  # <vault>/.vaultkg/config.yaml
  exclude:
    - templates
    - _inbox
  ```
- **Keep the default `--wipe`.** `--no-wipe` adds and updates nodes but never
  removes them, so deleted and renamed notes stay in the graph.
- **`--no-index` removes an existing vector index**, because an index from an
  earlier build no longer matches the graph. Run a full `build` before you
  use `query` or `pack` again.

## Where the graph is stored

`build` writes to `<vault>/.vaultkg/`:

| Path | Contents |
|---|---|
| `graph.sqlite` | Nodes and edges |
| `vectors.sqlite` | The vector index (full builds only) |
| `snapshots/` | Metric snapshots from `vaultkg snapshot save` |

Obsidian ignores dot-folders, so the store never shows up as a note. If the
vault is a git repository, ignore the databases and keep the snapshots:

```gitignore
.vaultkg/*.sqlite
.vaultkg/*.sqlite-*
```

If a sync service copies the vault between devices, exclude `.vaultkg/` there
and rebuild on each device.
