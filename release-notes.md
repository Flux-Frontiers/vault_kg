# Release Notes -- v0.6.2

> Released: 2026-12-10

A maintenance release that repairs VaultKG's page on PyPI, where the README's
images were broken. It also brings a new logo and refreshed locked
dependencies. The package code does not change.

## What changed

**README images show on PyPI.** They used paths that only work on GitHub, and
now use absolute URLs.

**A new logo.** The wikilink: the double brackets of an Obsidian link, drawn
around two joined notes. It is the README banner and the docs site's icon.

**Dependencies are refreshed.** The lock takes kgmodule-utils 0.35.0, filelock
4.5.0, and sentence-transformers 5.7.0, which kgmodule-utils now caps below 6.

## Upgrading

`pip install -U vault-kg`; add `--refresh` if your installer caches the index.
Existing vault graphs stay valid.

---

_Full changelog: [CHANGELOG.md](CHANGELOG.md)_
