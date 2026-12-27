# MCP server

`vaultkg mcp` serves one built vault to any MCP client: Claude Code, Cursor,
GitHub Copilot or Claude Desktop. `vaultkg-mcp` is the same command under its
older name. Build the vault first; the server doesn't build it. It starts in
any folder; while `<vault>/.vaultkg/graph.sqlite` doesn't exist, each tool call
returns a `no graph` error, and nothing is written.

The server is built on the fleet's shared base, `kg_utils.mcp`, so its first
five tools have the same names and arguments as every other fleet KG server.

## Configure a client

Add the server to the client's MCP configuration, such as `.mcp.json`:

```json
{
  "mcpServers": {
    "vaultkg": {
      "command": "vaultkg",
      "args": ["mcp", "--repo", "/path/to/vault"]
    }
  }
}
```

| Option | Meaning |
|---|---|
| `--repo DIRECTORY` | Vault root. Default `.`. `vaultkg-mcp` also takes `--vault` |
| `--db PATH` | Graph database. Default `<vault>/.vaultkg/graph.sqlite` |
| `--vectors PATH` | Vector index. Default `<vault>/.vaultkg/vectors.sqlite` |
| `--model NAME` | Embedding model. Default the one the vault was built with |
| `--transport [stdio\|streamable-http]` | MCP transport. Default `stdio` |
| `--host`, `--port` | Bind address for `streamable-http`. Default `127.0.0.1:8765` |
| `--manifest` | Print the tools as JSON and exit, without opening the graph |
| `--write-plugin DIRECTORY` | Write the Claude Code plugin's generated files to the directory and exit |

## Claude Code plugin

In Claude Code, install the `vaultkg` plugin instead of adding the entry
above. It starts the server for the open project and adds the `vaultkg`
skill. The plugin runs the globally installed `vaultkg` and never installs
Python, so [install the tool](getting-started.md#install) first.

```
/plugin marketplace add Flux-Frontiers/KGRAG
/plugin install vaultkg@flux-frontiers
```

In `/plugin`, turn on auto-update for the `flux-frontiers` marketplace to get
each release.

- **Tool names.** Under the plugin, each tool is named
  `mcp__plugin_vaultkg_vaultkg__<tool>`, for example
  `mcp__plugin_vaultkg_vaultkg__query`. Every tool and its parameters are
  listed in
  [`plugin/skills/vaultkg/references/tools.md`](https://github.com/Flux-Frontiers/vault_kg/blob/main/plugin/skills/vaultkg/references/tools.md),
  which is generated from the server.
- **What it serves.** The plugin passes the open project as `--repo`, so it
  serves the vault in the project that Claude Code is opened in. In a project
  with no `.vaultkg/graph.sqlite`, the server still starts. Each tool call
  returns `vaultkg: no graph at <project>/.vaultkg/graph.sqlite. Build it
  before serving it, or point --repo/--db at the built one.` and writes
  nothing to the project. A vault built later in the session answers without
  a restart.
- **One server per vault.** If the open project is the vault, remove its
  `vaultkg` entry from `.mcp.json`, or Claude Code starts the server twice.

### A default vault for every project

To query one vault from every project, name it as the plugin's default store.
Set `VAULTKG_REPO` to the vault's absolute path in the `env` block of
`~/.claude/settings.json`, then restart Claude Code:

```json
{"env": {"VAULTKG_REPO": "/path/to/vault"}}
```

- **The project comes first.** A project's own built vault answers. The
  default vault answers in every project that has none, and the server says so
  on stderr.
- **Nothing is written** to a project that has no vault.
- **If neither opens,** the tool error names both paths.
- **An explicit `--db` or `--vectors`** turns the default off.

`VAULTKG_REPO` is read by `vaultkg mcp` wherever it runs, not only under the
plugin.

To serve a vault outside the project without the plugin, add it to that
project's `.mcp.json`, as in
[Configure a client](#configure-a-client). `vaultkg-mcp --vault
/path/to/vault` is the same command as `vaultkg mcp --repo /path/to/vault`:

```json
{
  "mcpServers": {
    "vaultkg": {
      "command": "vaultkg-mcp",
      "args": ["--vault", "/path/to/vault"]
    }
  }
}
```

Tools from an entry named `vaultkg` are named `mcp__vaultkg__<tool>`.

## Codex plugin

The same plugin installs in Codex. Install the tool globally as above, then:

```bash
codex plugin marketplace add Flux-Frontiers/KGRAG
codex plugin add vaultkg@flux-frontiers
```

Remove any `[mcp_servers.vaultkg]` entry from `.codex/config.toml`: it takes
precedence over the plugin's server. The plugin forwards `VAULTKG_REPO`,
`KG_EMBED_DEVICE` and `KGRAG_MODEL_DIR` from your environment.

## Regenerating the plugin

To regenerate the plugin's files after you change a tool, run
`vaultkg mcp --write-plugin plugin` from the repository root.
`tests/test_plugin.py` fails until you do.

## Tools

| Tool | Returns |
|---|---|
| `stats()` | Nodes and edges by kind and relation (the fleet stats shape), plus note, heading, tag and unresolved-link counts |
| `query(q, k, hop, max_nodes, rels)` | Semantic hits on notes and sections, expanded along their links |
| `pack(q, k, hop, max_nodes, rels)` | The same search with each note's or section's text, as Markdown |
| `get_node(node_id)` | One node and its metadata: title, tags, aliases, status, dates |
| `neighbors(node_id, rels, direction, limit)` | A node's edges in either direction and the nodes at their far ends |
| `note_links(node_id, direction, rel, limit)` | Outgoing links, or with `direction="in"` backlinks, including links to the note's sections |
| `analyze_vault()` | The [graph-health report](health.md) |
| `snapshot_list(limit)` | Saved snapshots, newest first |
| `snapshot_show(key)` | One snapshot; `key="latest"` for the newest |
| `snapshot_diff(key_a, key_b)` | The change between two snapshots |

`query` and `pack` need the `semantic` extra and a build with the
vector index; without one they return an error saying so. Both rank
[deprecated notes](graph.md#status) lower and put their replacements first.

A `node_id` is a node id or a note's vault path, as on the command line.
`note_links` returns, for each link, the relation, the node at the other end,
the evidence (source line numbers and aliases), and `via`, the node the link
lands on, which for a backlink may be one of the note's sections.

## Argument bounds

Arguments are checked before they reach the graph. Out-of-range values are
rejected with a message naming the range, never clamped.

| Argument | Allowed |
|---|---|
| `k` | 1-100 |
| `hop` | 0-5 |
| `max_nodes`, `limit` | 1-500 |
| `q` | 1-2000 characters |
| `node_id` | 1-500 characters |
| snapshot keys | a tag or timestamp; never a path |

The server opens the graph when a session starts and closes it when the
session ends. Before vault-kg's port to `kg_utils.mcp`, `stats`, `query` and
`pack` were `graph_stats`, `query_vault` and `pack_vault`.
