# Release Notes -- v0.9.0

> Released: 2026-12-27

VaultKG now reads the typed links that Google's Knowledge Compiler writes, and
notes marked as deprecated no longer outrank the notes that replace them.

## What changed

**Open Knowledge Format links.** These vaults keep typed links in frontmatter
as file paths, and VaultKG used to drop them. A path, a Markdown link or a note
name under an `x-kc-` key is now a typed edge, so `x-kc-extends` gives
`EXTENDS`. Paths under `superseded_by`, `supersedes`, `extends`, `contradicts`,
`corroborates` and `complements` work the same way. A wikilink under
`x-kc-extends` also gives `EXTENDS` now, not `X_KC_EXTENDS`.

**Note status.** A note's `status` is stored on the note and its sections. One
value changes ranking: a `deprecated` note comes after current notes at the
same hop, and the note that supersedes it takes its place. `vaultkg query`
marks both.

**Links that start with a slash.** A Markdown link such as `/index.md` now
resolves from the vault root only. A file of the same name beside the linking
note used to win.

**Codex.** The `vaultkg` plugin installs in Codex as well as Claude Code, from
the same `flux-frontiers` marketplace.

## Upgrading

`uv tool upgrade vault-kg` for a global install, or `pip install -U vault-kg`
for library use. It needs kgmodule-utils 0.40.0. Run `vaultkg build` on each
vault to pick up the new links and statuses. If you filter on `X_KC_` relation
names, drop the prefix.

---

_Full changelog: [CHANGELOG.md](CHANGELOG.md)_
