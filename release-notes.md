# Release Notes -- v0.8.0

> Released: 2026-12-20

The VaultKG server now starts in any folder, and one vault can answer from
every project. Under the Claude Code plugin this means the `vaultkg` tools are
present in every session, and a wiki kept in its own repository is reachable
from all of them. The graph, the CLI and the tools themselves do not change.

## What changed

**The server starts in any folder.** VaultKG now needs kgmodule-utils 0.39.0,
which opens the vault on the first tool call. In a project with no built
vault, the session used to fail at startup and Claude Code showed no tools.
Now each tool call returns the `no graph` error, nothing is written to the
project, and a vault built later in the session answers without a restart.

**A default vault for every project.** Set `VAULTKG_REPO` to a built vault's
absolute path, for example in the `env` block of `~/.claude/settings.json`.
A project's own vault still answers first; the default vault answers in
every project that has none. An explicit `--db` or `--vectors` turns the
default off.

**Documentation.** The README, the MCP guide and the plugin's skill describe
both changes. They no longer suggest a second, user-scope server for a vault
outside the project; the default vault replaces it.

## Upgrading

`uv tool upgrade vault-kg` for a global install, or `pip install -U vault-kg`
for library use. No rebuild is needed. If you added a user-scope `vaultkg`
server to reach one vault from every project, remove it
(`claude mcp remove vaultkg -s user`) and set `VAULTKG_REPO` instead, then
restart Claude Code.

---

_Full changelog: [CHANGELOG.md](CHANGELOG.md)_
