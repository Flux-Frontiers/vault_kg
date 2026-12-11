# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.6.2] - 2026-12-10

### Added

- **An Art Techno logo.** The wikilink: the double brackets of an Obsidian
  `[[link]]` drawn as gold and copper traces around a die joined to two
  notes, with the tagline EVERY EDGE IS A LINK. `scripts/build_logo.py` draws
  the mark, a 64 px icon and a banner as SVG under `assets/` and writes the
  PNGs. The README header shows the banner, and the docs site shows the icon
  as its header logo and favicon (`docs/assets/`, set in `mkdocs.yml`).

### Fixed

- **README images show on PyPI.** The README's images used repository-relative
  paths, which PyPI cannot resolve, so its project page showed broken images.
  They now use absolute `raw.githubusercontent.com` URLs pinned to `main`.

### Changed

- **Lock refresh.** kgmodule-utils moves from 0.31.0 to 0.35.0 and filelock
  to 4.5.0. kgmodule-utils caps sentence-transformers below 6, so the lock
  moves it from 6.1.0 to 5.7.0. Floors are unchanged.

## [0.6.1] - 2026-11-02

### Security

- **The `viz3d` extra floors quiltwright at 0.17.0**, the first quiltwright
  release that floors Pillow at 13.0.0, so the extra cannot pull Pillow
  12.3.0 and its 41 advisories in through it. The lock moves quiltwright to
  0.17.0.
- **Lock refresh** (#11): Pillow 13.0.0, certifi 2026.10.23, filelock 4.2.7,
  setuptools 84.2.1 and virtualenv 21.15.2.

## [0.6.0] - 2026-10-26

### Changed

- **BREAKING: the MCP server is built on `kg_utils.mcp`**, the fleet's shared
  server base (`kgrag_priv` MCP centralization plan, step 2). Needs
  kgmodule-utils 0.29.0: the floor is `kgmodule-utils[mcp]>=0.29.0`, and its
  `[mcp]` extra replaces the direct `mcp` pin. Tools take the canonical names
  every fleet KG server shares, with no aliases: `graph_stats` -> `stats`,
  `query_vault` -> `query`, `pack_vault` -> `pack`, plus the new `neighbors`.
  `get_node`, `note_links`, `analyze_vault` and the snapshot tools keep their
  names. Ten tools, the canonical five first. A missing node is now a tool
  error from `get_node`, not `null`.
- **`vaultkg mcp`** is the standard command (`--repo`, `--db`, `--vectors`,
  `--model`, `--transport stdio|streamable-http`, `--host`, `--port`,
  `--manifest`). `sse` is gone. `vaultkg-mcp` stays as the same command and
  still takes `--vault` for `--repo`, so existing configs keep working. The
  graph is opened per session and closed after.
- **BREAKING: `VaultKG.stats()` returns the fleet stats shape**:
  `{"kind", "nodes": {"total", "by_kind"}, "edges": {"total", "by_rel"}}` plus
  `meaningful_nodes`, `notes`, `headings`, `tags` and `unresolved`.

### Added

- **`VaultKG.neighbors()`** takes a note's vault path as well as its id, as
  `node()` does. It backs the `neighbors` tool.

### Fixed

- **`stats()` and the analysis report against kgmodule-utils 0.29.0.** Its
  `KGModule.stats()` no longer reports `node_counts`, so `notes`, `headings`,
  `tags` and `unresolved` read 0 and the report's counts tables came out
  empty, without a test failing for the tables. Both read the shape now.

## [0.5.0] - 2026-10-14

### Added

- **`vaultkg add PATH... --kind KIND`** converts source documents into
  `<raw_dir>/<KIND>/<slug>.md` with provenance frontmatter (source path,
  SHA-256, converter and version, when added, title, word count) through the
  SDK's converters: `pymupdf4llm` for PDF, `anydoc` for office formats,
  `pandoc` for `.tex` and `.html`, Markdown and text as they are. The
  original is copied to `<KIND>/files/` (`--no-copy` to skip). A file added
  again with the same content is `identical`; a different file under a taken
  name, or a differing original copy, is a `collision` and nothing is
  written; `--prefix` separates them. Exits 1 on any collision or failed
  conversion. Never touches the graph. New `ingest` extra. Sweep items 48 and
  79.
- **`raw_dir` config key** in `.vaultkg/config.yaml`: the vault-relative
  folder `vaultkg add` writes into (default `RAW`); a path outside the vault
  is rejected.

## [0.4.0] - 2026-10-14

### Changed

- **`vaultkg build` re-embeds only what changed.** It now calls the SDK's
  `KGModule.sync()` (kgmodule-utils 0.27.0): the graph is still rebuilt from
  the notes on disk, but only notes and sections whose index text is new or
  changed are embedded, and vectors of deleted notes are removed. The first
  build of a vault embeds everything once. `--full` re-embeds every note, the
  previous behavior; `--no-wipe` also takes that path. Sweep item 79.
- **`kgmodule-utils` floor raised to `>=0.27.0`** in core and every extra.

## [0.3.0] - 2026-10-14

### Added

- **Persistent build config: `.vaultkg/config.yaml`.** Its one key,
  `exclude`, lists folder names or globs to skip, and `VaultKG` reads it on
  construction, so the CLI, the MCP server, `viz3d` and the KGRAG adapter all
  build with the same excludes. `--exclude` adds to the stored list for one
  build. An unknown key or a malformed list is an error, not ignored.
  Motivated by a real leak: VaultKG doesn't read `.gitignore`, and a build
  run without the right `--exclude` indexed a gitignored folder of private
  notes, which the MCP server then served.

### Changed

- **Fleet floors raised to the latest releases:** `kgmodule-utils>=0.26.0`
  (core and every extra) and `quiltwright>=0.16.0`; relocked.

## [0.2.0] - 2026-09-22

### Added

- **Leaf size follows backlinks** in `vaultkg quilt` and `vaultkg viz3d`
  (`--size-by links`, the default): an unlinked note's leaf is 0.6x the base
  size, one backlink 1.0x, and hubs grow with the square root of their count
  to at most 2.5x. `--size-by none` draws every leaf one size. Both the
  organic and the schematic render honour it.
- **`vaultkg viz --edge-labels`.** Edge relations are now on hover and in the
  edge colour by default, not printed across the canvas, which kept a note's
  neighbourhood unreadable when nearly every edge is `LINKS_TO`.

### Changed

- **`kgmodule-utils` floor raised to `>=0.24.0`** in the core dependency and
  all three extras, for `KGModule.drop_index()`,
  `build_graph_html(edge_labels=)` and per-leaf sizes in `leaf_glyphs()`.
  `build --no-index` now drops a stale index through the SDK rather than
  deleting the files itself; the behaviour is unchanged.

## [0.1.0] - 2026-09-22

The first release.

### Added

- **VaultKG**, a `KGModule` for Obsidian-style Markdown vaults. Notes,
  headings (with line spans), tags (nested tags chained), attachments and
  unresolved link targets become nodes. Wikilinks, Markdown links, embeds,
  tags and typed links become edges. Typed links are Dataview inline fields
  (`supports:: [[X]]`) or frontmatter keys holding wikilinks. Everything is
  parsed, with no model extraction, so a vault always builds the same graph.
- **Obsidian link resolution**: exact path, relative path, then file name
  (same folder first, then the shortest path), then frontmatter `aliases`.
  `#Heading` anchors target the heading, and links matched by name among
  several same-named notes are marked `ambiguous`. Markdown links resolve as
  paths only. Names are NFC-folded, so macOS's decomposed file names match
  typed links. Links in code and `%%` comments are ignored.
- **Graph-health analysis** (`vaultkg analyze`): hubs, bridges (articulation
  points), wanted pages, orphans, islands, typed-link counts with every
  `contradicts` pair, tags, ambiguous links and unparseable frontmatter.
- **Fleet contracts**: frontmatter `date`/`created` map to the temporal keys
  `occurred_start`/`recorded_at`. The build stamps `_kgrag_meta` with the
  builder version, and snapshots go through the shared `SnapshotManager`.
- **`vaultkg` CLI**: `build`, `analyze`, `stats`, `query`, `pack`, `links`,
  `snapshot save|list|diff`, `viz`, `quilt` and `viz3d`. Numeric options are
  range-checked at parse time (`k` 1-100, `hop` 0-5, `--limit` 1-500).
- **Backlinks**: `vaultkg links --in` lists what links to a note, including
  links to its sections (`[[Note#Heading]]`), as Obsidian and `analyze`
  count them; each row names the node the link lands on. `VaultKG.node()`
  and `VaultKG.links()` back the CLI and the MCP server, and accept a node id
  or a note's vault path (`wiki/X`, `wiki/X.md`, `note:wiki/X.md`).
- **`vaultkg-mcp` server** (FastMCP, stdio or SSE): `graph_stats`,
  `query_vault`, `pack_vault`, `get_node`, `note_links`, `analyze_vault`,
  `snapshot_list`, `snapshot_show` and `snapshot_diff`. `query()`/`pack()`
  arguments are validated by the `KGModule` base; node ids, link limits and
  snapshot keys are validated before use, and a snapshot key can't name a
  path outside the snapshots directory. A `lifespan` hook closes the graph
  when the server stops, and the server refuses to start on an unbuilt vault.
- **Clear failures instead of wrong or silent results.** `build --no-index`
  removes an existing vector index, which would otherwise describe the
  previous graph. A full `build` without the `semantic` extra stops before
  writing anything, and `query` and `pack` report a missing index or extra
  as a one-line error naming the fix.
- **`vaultkg viz`**, the link graph as one self-contained interactive HTML
  page, rendered by the fleet's shared `kg_utils.viz` renderer. Notes are
  sized by backlinks and coloured by top-level folder. A root note shows its
  neighbourhood `--hops` links out, ringed in gold; without one, the most
  connected `--max-nodes` nodes. Headings are opt-in (`--headings`). Needs
  the `viz` extra.
- **`vaultkg quilt` and `vaultkg viz3d`**: the vault grown as a 3-D tree on
  the shared `kg_utils.viz3d` growth engine. The vault is the trunk, folders
  are limbs, notes are leaves at their folder's tip, and root notes ring the
  base. A flat vault grows from nested tags instead (`--group-by auto`).
  Leaves are coloured by top-level group, first tag, or backlink count
  (`--color-by`). `quilt` frames with the shared `frame_tree` rule, prints
  the depth budget, writes a Looking Glass quilt, and can `--cast` it;
  `viz3d` is an interactive viewer with a Cast to Looking Glass action.
  `--schematic` draws the layout with straight lines. Needs the `viz3d`
  extra.
- **A documentation site** at flux-frontiers.github.io/vault_kg (MkDocs
  Material): getting started, what the graph holds and how links resolve,
  graph health, a reference for every command, the views, the MCP server,
  KGRAG, and an API reference from the docstrings. Examples show real
  output. `docs.yml` builds it with `--strict` on every pull request and
  deploys it to GitHub Pages from `main`. `tests/test_docs_coverage.py`
  fails when a command, an MCP tool or a module is missing from the site, or
  a page is missing from the nav.
- **Fleet tooling**: Poetry lock, a `dev` group (pytest, pytest-cov, ruff, ty,
  pre-commit, detect-secrets) and a `docs` group, pre-commit hooks that call
  the venv directly, a 90% coverage floor, and `[tool.pycodekg]`/
  `[tool.dockg]` index settings. CI runs lint, `ty`, the suite on Python 3.12
  and 3.13 with the `viz` and `viz3d` extras on a headless display (failing
  on any skip), and an installed-wheel job that loads every console script,
  builds a vault end to end, and imports every submodule. `release.yml`
  publishes to PyPI by trusted publishing.
