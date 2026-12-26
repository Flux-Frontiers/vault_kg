# What the graph holds

Everything in the graph is parsed from the notes: frontmatter is YAML, a
heading is an ATX `#` line, a link is `[[...]]` or `[...](x.md)`. Nothing is
inferred from prose, so every edge is one the author wrote.

## Nodes

| Kind | Id | From |
|---|---|---|
| `note` | `note:<path>` | every `.md` file |
| `heading` | `heading:<path>#<slug>` | every ATX heading, as a section with its line span |
| `tag` | `tag:<tag>` | `#tag` and frontmatter `tags:`; nested tags chain (`#ml` -> `#ml/retrieval`) |
| `attachment` | `attachment:<path>` | an embedded or linked non-Markdown file |
| `symbol` | `missing:<target>` | a link target no file answers to (Obsidian's "unresolved links") |

A repeated heading in one note gets a numbered id (`#notes`, `#notes~2`), so
two builds of the same vault always produce the same ids. Missing targets are
kept out of search results; they are gaps in the vault, not notes.

## Edges

| Relation | From |
|---|---|
| `LINKS_TO` | `[[Page]]`, `[[Page\|alias]]`, `[text](page.md)`, `[text](folder/)` |
| `EMBEDS` | `![[Page]]`, `![[image.png]]` |
| `CONTAINS` | note -> heading -> subheading, tag -> nested tag |
| `TAGGED` | note -> tag |
| typed | Dataview inline fields (`(supports:: [[X]])`, `- up:: [[Home]]`) and frontmatter keys holding wikilinks (`contradicts: ["[[Y]]"]`) or OKF paths (`superseded_by: "/wiki/Y.md"`) |

A typed link's key becomes its relation, upper-cased: `supports::` is
`SUPPORTS`, a frontmatter `extends:` key is `EXTENDS`. Any key works, so a
vault's own vocabulary becomes its relations. Frontmatter keys that describe
the note itself (`aliases`, `tags`, `title`, `type`, `cssclasses`, `publish`)
are never read as links.

Repeated links between the same two nodes with the same relation are one edge.
Its evidence records how many times the link was written, the lines it was
written on, and the aliases it was written with.

### Open Knowledge Format vaults

The [Open Knowledge Format](https://github.com/open-knowledge-format/open-knowledge-format)
(OKF), which Google's
[Knowledge Compiler](https://github.com/GoogleCloudPlatform/knowledge-compiler)
writes, puts typed links in frontmatter as file paths:

```yaml
x-kc-extends:
  - "/wiki/concepts/Cloud Run Serverless Containers.md"
x-kc-supersedes:
  - "/wiki/concepts/Legacy Unpartitioned Daily Batch Table.md"
```

VaultKG reads a path or a Markdown link under these keys:

- Any `x-kc-` key. The prefix is dropped, so `x-kc-extends` is `EXTENDS`, the
  same relation as `extends::`. A bare note name works here too.
- `superseded_by`, `supersedes`, `extends`, `contradicts`, `corroborates` and
  `complements`, when the value is a `.md` path or a Markdown link.

A path in any other key is not a link, and neither is a URL. Built on
Knowledge Compiler's starter vault, `vaultkg links` lists:

```text
CORROBORATES -> note:wiki/patterns/Partition Filter Enforcement Guardrail.md
EXTENDS      -> note:wiki/concepts/Cloud Run Serverless Containers.md
SUPERSEDES   -> note:wiki/concepts/Legacy Unpartitioned Daily Batch Table.md
...
```

## Status

A note's frontmatter `status` is stored, lower-cased, on the note and on its
sections. One value changes how `query` and `pack` rank: `deprecated`.

- A deprecated note ranks behind the current notes at the same hop, and its
  score is multiplied by 0.4 (`relevance.status_factor`). It is never hidden.
- Its replacement takes its place and its score, and
  `relevance.replaces` names the old note. The replacement is the note its
  `superseded_by` points at, or a note whose `supersedes` points at it.
- With `--hop 0` no links are followed, so nothing is promoted.

Every other status, such as `draft`, `archived` or a vault's own
`in-progress`, is recorded and leaves ranking alone.

## How links resolve

Links resolve the way Obsidian resolves them, in this order:

1. The exact vault path.
2. A path relative to the linking note.
3. The file name, in the same folder first, then the shortest path.
4. A frontmatter `aliases` entry.

- `[[Page#Heading]]` points at the heading, when the note has one by that
  name.
- A Markdown link is a path, relative to the note or to the vault root, and
  never resolves by name. One that starts with `/` is from the vault root only.
- A link that matched several same-named notes is marked `ambiguous`, and
  `analyze` counts those links. Link by path to make one exact.
- Wikilinks inside fenced code, inline code and `%% comments %%` are ignored.
- Names are compared case-insensitively and Unicode-normalized, so
  `[[Café]]` finds `Café.md` on macOS, which stores names decomposed.

## Links and backlinks

`vaultkg links` lists what a node links to:

```bash
vaultkg links --vault ~/brain wiki/concepts/Retrieval
```

```text
CONTAINS     -> heading:wiki/concepts/Retrieval.md#retrieval-augmented-generation
EMBEDS       -> attachment:assets/diagram.png
EXTENDS      -> note:wiki/concepts/Search.md
LINKS_TO     -> missing:nowhere
LINKS_TO     -> note:wiki/concepts/Search.md
SUPPORTS     -> note:wiki/sources/Lost in the Middle.md
TAGGED       -> tag:core
...
```

With `--in` it lists what links to it. A note's backlinks include links to
any of its sections, as in Obsidian, and name the section:

```bash
vaultkg links --vault ~/brain --in wiki/concepts/Retrieval
```

```text
LINKS_TO     <- note:index.md
LINKS_TO     <- note:wiki/concepts/Search.md  (#failure-modes)
LINKS_TO     <- note:wiki/sources/Lost in the Middle.md
LINKS_TO     <- note:wiki/sources/Search.md
```

`--rel SUPPORTS` narrows either list to one relation.

## Dates

Frontmatter `date` becomes the fleet's `occurred_start`, and `created`
becomes `recorded_at`, so KGRAG time-scoped queries can filter notes by date.
File modification times are not used, because they change on every clone.
