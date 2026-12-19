# Release Notes -- v0.7.0

> Released: 2026-12-19

VaultKG now ships as a Claude Code plugin. Install it from the fleet
marketplace and Claude Code starts the `vaultkg` MCP server for the vault in
the project you open, with a skill that explains how to build a vault and use
its tools. The graph, the CLI and the MCP tools themselves do not change.

## What changed

**The `vaultkg` Claude Code plugin.** It lives in `plugin/` and runs the
globally installed `vaultkg`, never a project virtualenv's copy. Add it with
`/plugin marketplace add Flux-Frontiers/KGRAG` and
`/plugin install vaultkg@flux-frontiers`. The plugin's generated files come
from the new `vaultkg mcp --write-plugin` option, and a test fails when they go
stale.

**Install as a global tool.** The README and the docs now lead with
`uv tool install 'vault-kg[semantic,viz,viz3d,ingest]'`, the copy the plugin
runs. `pip install` remains the route for library use. The repository's own
`.mcp.json` no longer defines servers, since the plugins provide them.

**Dependencies.** VaultKG now needs kgmodule-utils 0.37.0, which provides the
plugin writer. The lock is refreshed across the board, including
huggingface-hub 2.8.0, transformers 5.27.1 and torch 2.16.0.

## Upgrading

`uv tool upgrade --refresh vault-kg` for an existing global install, or
`pip install -U vault-kg` for library use, then install the plugin as above.
Existing vault graphs stay valid and need no rebuild.

---

_Full changelog: [CHANGELOG.md](CHANGELOG.md)_
