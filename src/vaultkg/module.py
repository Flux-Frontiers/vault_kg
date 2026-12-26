"""module.py -- VaultKG, the KGModule for Obsidian-style Markdown vaults."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from kg_utils.extractor import KGExtractor
from kg_utils.pipeline import (
    KGModule,
    compute_span,
    docstring_signal,
    lexical_overlap_score,
    make_snippet,
    query_tokens,
    read_source,
    safe_join,
)
from kg_utils.specs import QueryResult, SnippetPack
from kg_utils.store import GraphStore
from kg_utils.validation import bounded_int

from vaultkg import __version__
from vaultkg.analysis import VaultHealth, note_of, render_report, vault_health
from vaultkg.extractor import STRUCTURAL_RELS, VaultExtractor

_KIND_PRIORITY = {"note": 0, "heading": 1, "tag": 2, "attachment": 3}

#: Node id prefixes the extractor writes (``missing:`` is an unresolved target).
_ID_PREFIXES = ("note:", "heading:", "tag:", "attachment:", "missing:")
#: Upper bound on :meth:`VaultKG.links` results and on node id length.
MAX_LIMIT = 500
MAX_ID_LEN = 500

#: The ``status`` that marks a note as out of date, and the factor its search
#: score is multiplied by. Both follow the Open Knowledge Format and Google's
#: Knowledge Compiler. Other values (``draft``, ``archived``, a vault's own)
#: are recorded on the node but leave ranking alone.
DEPRECATED = "deprecated"
DEPRECATED_FACTOR = 0.4

#: What the SDK's generic ``GraphStore.stats()`` computes for a code graph. A
#: vault has no modules or functions, so these are dropped rather than
#: reported as zero.
_CODE_GRAPH_KEYS = frozenset(
    {"module_count", "class_count", "function_count", "method_count", "docstring_coverage"}
)

#: Build settings stored in the vault, so every entry point (CLI, MCP server,
#: KGRAG adapter) builds with the same excludes.
CONFIG_FILE = Path(".vaultkg") / "config.yaml"
_CONFIG_KEYS = frozenset({"exclude", "raw_dir"})
#: Default folder for ``vaultkg add`` sources.
DEFAULT_RAW_DIR = "RAW"


def load_config(repo_root: str | Path) -> dict[str, Any]:
    """Read ``<vault>/.vaultkg/config.yaml``.

    The file is optional. ``exclude`` is a list of folder names or glob
    patterns, the same values ``vaultkg build --exclude`` takes. ``raw_dir``
    is the vault-relative folder ``vaultkg add`` writes sources into
    (default :data:`DEFAULT_RAW_DIR`).

    :param repo_root: Vault root.
    :return: ``{"exclude": [...]}`` plus ``"raw_dir"`` when set; empty when
        the file is absent.
    :raises ValueError: The file is not a mapping, has an unknown key,
        ``exclude`` is not a list of non-empty strings, or ``raw_dir`` is not
        a relative folder inside the vault.
    """
    path = Path(repo_root) / CONFIG_FILE
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a mapping, got {type(data).__name__}")
    unknown = sorted(set(data) - _CONFIG_KEYS)
    if unknown:
        raise ValueError(f"{path}: unknown keys {unknown}; allowed: {sorted(_CONFIG_KEYS)}")
    exclude = data.get("exclude") or []
    if not isinstance(exclude, list) or not all(isinstance(x, str) and x for x in exclude):
        raise ValueError(f"{path}: exclude must be a list of non-empty strings")
    out: dict[str, Any] = {"exclude": exclude}
    if "raw_dir" in data:
        raw_dir = data["raw_dir"]
        parts = Path(raw_dir).parts if isinstance(raw_dir, str) else ()
        if not parts or Path(raw_dir).is_absolute() or ".." in parts:
            raise ValueError(f"{path}: raw_dir must be a relative folder inside the vault")
        out["raw_dir"] = raw_dir
    return out


class VaultKG(KGModule):
    """Knowledge graph over one Markdown vault.

    Artefacts live in ``<vault>/.vaultkg/``; Obsidian ignores dot-folders, so
    they never show up as notes.

    :param repo_root: Vault root.
    :param exclude: Directory names or glob patterns to skip when building,
        added to those in ``.vaultkg/config.yaml`` and to every dot-directory
        and ``node_modules``.
    :param kwargs: Passed to :class:`kg_utils.pipeline.KGModule`
        (``db_path``, ``vectors_path``, ``model``...).
    """

    _default_dir = ".vaultkg"

    def __init__(
        self,
        repo_root: str | Path,
        db_path: str | Path | None = None,
        vectors_path: str | Path | None = None,
        *,
        exclude: list[str] | tuple[str, ...] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(repo_root, db_path, vectors_path, **kwargs)
        configured = load_config(self.repo_root).get("exclude", [])
        # Arguments add to the stored list; order kept, duplicates dropped.
        self.exclude = tuple(dict.fromkeys([*configured, *(exclude or ())]))

    # ------------------------------------------------------------ contract
    def kind(self) -> str:
        return "vault"

    def make_extractor(self) -> KGExtractor:
        return VaultExtractor(self.repo_root, {"exclude": list(self.exclude)})

    def _post_build_hook(self, store: GraphStore) -> None:
        """Stamp the builder version KGRAG reads (``docs/KG_BUILDER_VERSION_SPEC.md``)."""
        con = store.con
        con.execute(
            "CREATE TABLE IF NOT EXISTS _kgrag_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        con.executemany(
            "INSERT OR REPLACE INTO _kgrag_meta (key, value) VALUES (?, ?)",
            [
                ("builder_name", "vault_kg"),
                ("builder_version", __version__),
                ("built_at", datetime.now(UTC).isoformat()),
            ],
        )
        con.commit()

    def _kind_priority(self, kind: str) -> int:
        return _KIND_PRIORITY.get(kind, 99)

    def relations(self) -> tuple[str, ...]:
        """Every relation in the built graph, structural ones first.

        Typed links are whatever keys a vault uses (``SUPPORTS``, ``UP``...),
        so query expansion follows the relations actually present rather than
        a fixed list.
        """
        present = {r[0] for r in self.store.con.execute("SELECT DISTINCT rel FROM edges")}
        return tuple(r for r in STRUCTURAL_RELS if r in present) + tuple(
            sorted(present - set(STRUCTURAL_RELS))
        )

    def query(
        self, q: str, *, k: int = 8, hop: int = 1, rels: tuple[str, ...] | None = None, **kw: Any
    ) -> QueryResult:
        """Semantic seeding plus link expansion.

        :param q: Natural-language query.
        :param k: Seed hits.
        :param hop: Expansion hops along links, embeds, tags and headings.
        :param rels: Relations to expand along; default every relation present.
        :return: Ranked nodes and the edges among them. Deprecated notes are
            demoted; see :meth:`_demote_deprecated`.
        """
        rels = rels or self.relations()
        if not self._has_deprecated():
            return super().query(q, k=k, hop=hop, rels=rels, **kw)
        # Rank the whole expansion, then cut: a replacement past the cap must
        # still be able to take its deprecated note's place.
        cap = kw.pop("max_nodes", 25)
        self._validate_query_args(q, k=k, hop=hop, max_nodes=cap)
        res = super().query(q, k=k, hop=hop, rels=rels, max_nodes=self.max_max_nodes, **kw)
        self._demote_deprecated(res, cap)
        return res

    def pack(
        self, q: str, *, k: int = 8, hop: int = 1, rels: tuple[str, ...] | None = None, **kw: Any
    ) -> SnippetPack:
        """Like :meth:`query`, with each note or section's source text attached.

        :param q: Natural-language query.
        :param k: Seed hits.
        :param hop: Expansion hops.
        :param rels: Relations to expand along; default every relation present.
        :return: The pack, with deprecated notes demoted as in :meth:`query`.
        """
        rels = rels or self.relations()
        if not self._has_deprecated():
            return super().pack(q, k=k, hop=hop, rels=rels, **kw)
        cap = kw.pop("max_nodes", 15)
        self._validate_query_args(q, k=k, hop=hop, max_nodes=cap)
        res = super().pack(q, k=k, hop=hop, rels=rels, max_nodes=None, **kw)
        span = {"context": kw.get("context", 5), "max_lines": kw.get("max_lines", 60)}
        self._demote_deprecated(res, cap, snippet_span=span)
        return res

    def _has_deprecated(self) -> bool:
        """Whether any note in the built graph is deprecated."""
        sql = "SELECT 1 FROM nodes WHERE json_extract(metadata, '$.status') = ? LIMIT 1"
        return self.store.con.execute(sql, (DEPRECATED,)).fetchone() is not None

    def _replacements(self, note_id: str) -> set[str]:
        """Notes that replace one: its ``SUPERSEDED_BY``, or what ``SUPERSEDES`` it.

        :param note_id: A ``note:`` id.
        :return: ``note:`` ids.
        """
        rows = self.store.con.execute(
            "SELECT dst FROM edges WHERE src = ? AND rel = 'SUPERSEDED_BY' "
            "UNION SELECT src FROM edges WHERE dst = ? AND rel = 'SUPERSEDES'",
            (note_id, note_id),
        )
        return {n for (nid,) in rows if (n := note_of(nid))} - {note_id}

    def _fetch_replacement(
        self, note_id: str, old: dict[str, Any], q: str, snippet_span: dict[str, int] | None
    ) -> dict[str, Any] | None:
        """A replacement note the expansion did not reach, as a result node.

        A search that hits a *section* of a deprecated note is a hop short of
        the note's own links, so the replacement is read from the store.

        :param note_id: The replacement.
        :param old: The deprecated node's ``relevance``.
        :param q: The query.
        :param snippet_span: ``context`` and ``max_lines`` for a pack's
            snippet, or ``None`` for a query.
        :return: The node, or ``None`` if the store has none.
        """
        node = self.store.node(note_id)
        if node is None or (node.get("metadata") or {}).get("status") == DEPRECATED:
            return None
        node["relevance"] = {
            **old,
            "lexical": lexical_overlap_score(query_tokens(q), node),
            "docstring_signal": docstring_signal(node.get("docstring")),
            "hop": old["hop"] + 1,
        }
        if snippet_span is not None:
            path = node["module_path"]
            lines, digest = read_source(safe_join(self.repo_root, path))
            recorded = self.store.source_hashes() or {}
            # As in the base pack: no text from a file changed since the build.
            if lines and digest == recorded.get(path, digest):
                start, end = compute_span(
                    node["kind"],
                    node["lineno"],
                    node["end_lineno"],
                    file_nlines=len(lines),
                    **snippet_span,
                )
                node["snippet"] = make_snippet(path, lines, start, end)
        return node

    def _demote_deprecated(
        self,
        res: QueryResult | SnippetPack,
        cap: int | None,
        snippet_span: dict[str, int] | None = None,
    ) -> None:
        """Rank deprecated notes last among equals and put replacements in their place.

        A node of a deprecated note moves behind the current nodes at the same
        hop, and its score is multiplied by :data:`DEPRECATED_FACTOR` (recorded
        as ``relevance["status_factor"]``), so it also ranks lower when KGRAG
        merges several graphs by score. Its replacement takes the vacated rank and score and names the note it
        replaces in ``relevance["replaces"]``. Finding a replacement follows a
        link, so ``hop=0`` only demotes. Nothing is dropped except by ``cap``.

        :param res: Result to reorder in place, ranked best first.
        :param cap: Most nodes to keep, or ``None`` for all.
        :param snippet_span: See :meth:`_fetch_replacement`.
        """
        rank: dict[str, tuple[int, bool, int]] = {}
        first: dict[str, dict[str, Any]] = {}  # note id -> its best current node
        outdated: list[tuple[int, dict[str, Any]]] = []
        for i, n in enumerate(res.nodes):
            is_old = (n.get("metadata") or {}).get("status") == DEPRECATED
            rank[n["id"]] = (n["relevance"]["hop"], is_old, i)
            if is_old:
                outdated.append((i, n))
            elif owner := note_of(n["id"]):
                first.setdefault(owner, n)
        for i, n in outdated:
            old, note_id = n["relevance"], note_of(n["id"]) or ""
            for replacement in sorted(self._replacements(note_id)):
                new = first.get(replacement)
                if new is None and old["hop"] < res.hop:
                    new = self._fetch_replacement(replacement, old, res.query, snippet_span)
                    if new is not None:
                        first[replacement] = new
                        rank[new["id"]] = (new["relevance"]["hop"], False, i)
                        res.nodes.append(new)
                if new is None:
                    continue
                rank[new["id"]] = min(rank[new["id"]], (old["hop"], False, i))
                new["relevance"].setdefault("replaces", note_id)
                for key in ("score", "semantic"):
                    new["relevance"][key] = max(new["relevance"][key], old[key])
        for _, n in outdated:
            n["relevance"]["status_factor"] = DEPRECATED_FACTOR
            for key in ("score", "semantic"):
                n["relevance"][key] *= DEPRECATED_FACTOR
        res.nodes = sorted(res.nodes, key=lambda n: rank[n["id"]])[:cap]
        res.edges = self.store.edges_within({n["id"] for n in res.nodes})
        res.returned_nodes = len(res.nodes)

    # ------------------------------------------------------------ reporting
    def stats(self) -> dict[str, Any]:
        """Store counts, plus note/link figures a vault owner cares about.

        :return: The fleet stats shape (``kind``, ``nodes``, ``edges``;
            :mod:`kg_utils.stats`), ``meaningful_nodes`` (everything but
            unresolved targets), plus ``notes``, ``headings``, ``tags``,
            ``unresolved``.
        """
        s = {k: v for k, v in super().stats().items() if k not in _CODE_GRAPH_KEYS}
        nc = s["nodes"]["by_kind"]
        s["notes"] = nc.get("note", 0)
        s["headings"] = nc.get("heading", 0)
        s["tags"] = nc.get("tag", 0)
        s["unresolved"] = nc.get("symbol", 0)
        return s

    # ------------------------------------------------------------ lookup
    def node(self, node_id: str) -> dict[str, Any] | None:
        """One node, by id or by the note's vault path.

        :param node_id: ``note:wiki/X.md``, ``heading:...``, ``tag:...``, or a
            bare vault path such as ``wiki/X.md`` or ``wiki/X``.
        :return: The node, or ``None`` if there is none.
        :raises ValueError: On an empty or over-long id.
        """
        return self.store.node(normalize_node_id(node_id))

    def neighbors(
        self,
        node_id: str,
        *,
        rels: tuple[str, ...] | list[str] | None = None,
        direction: str = "both",
        limit: int = 50,
    ) -> dict[str, Any] | None:
        """A node's one-hop neighborhood, by id or by the note's vault path.

        :meth:`kg_utils.pipeline.KGModule.neighbors`, with the id normalized
        as :meth:`node` does.

        :param node_id: Node id, or a bare vault path such as ``wiki/X``.
        :param rels: Relation types to follow, or ``None`` for all of them.
        :param direction: ``"out"``, ``"in"`` or ``"both"``.
        :param limit: Most edges, 1-500.
        :return: ``{"node", "edges", "nodes"}``, or ``None`` if there is no such node.
        :raises ValueError: On an empty or over-long id, or a bad argument.
        """
        return super().neighbors(
            normalize_node_id(node_id), rels=rels, direction=direction, limit=limit
        )

    def links(
        self, node_id: str, *, direction: str = "out", rel: str = "", limit: int = 50
    ) -> list[dict[str, Any]]:
        """Links at a node: what it links to, or what links to it (backlinks).

        A note's backlinks include links to any of its sections
        (``[[Note#Heading]]``), as Obsidian counts them.

        :param node_id: Node id or vault path, as for :meth:`node`.
        :param direction: ``"out"`` (the node is the source) or ``"in"``.
        :param rel: One relation (``LINKS_TO``, ``SUPPORTS``...), or ``""`` for all.
        :param limit: Links returned, 1-500.
        :return: ``{rel, node, kind, name, evidence, via}`` per link, ordered
            by relation then node id. ``via`` is the node the link lands on:
            the node itself, or for a note's backlinks, the section a link
            points into.
        :raises ValueError: On a bad id, direction or limit.
        """
        nid = normalize_node_id(node_id)
        if direction not in ("out", "in"):
            raise ValueError(f"direction must be 'out' or 'in', got {direction!r}")
        bounded_int("limit", limit, 1, MAX_LIMIT)
        near, far = ("src", "dst") if direction == "out" else ("dst", "src")
        where = f"e.{near} = ?"
        params: list[Any] = [nid]
        if direction == "in" and nid.startswith("note:"):
            # A link to one of the note's sections is a backlink to the note,
            # as Obsidian and analyze() count it. Headings are matched by id
            # prefix as a range, which needs no escaping of % or _ in paths.
            # The note's own heading tree (CONTAINS among its sections) is
            # structure inside the note, not a link to it.
            lo = "heading:" + nid.removeprefix("note:") + "#"
            hi = lo[:-1] + chr(ord("#") + 1)
            where = (
                "(e.dst = ? OR (e.dst >= ? AND e.dst < ?)) "
                "AND e.src != ? AND NOT (e.src >= ? AND e.src < ?)"
            )
            params = [nid, lo, hi, nid, lo, hi]
        if rel:
            where += " AND e.rel = ?"
            params.append(rel.strip().upper())
        sql = (
            f"SELECT e.rel, e.{far}, n.kind, n.name, e.evidence, e.{near} FROM edges e "
            f"LEFT JOIN nodes n ON n.id = e.{far} WHERE {where} "
            f"ORDER BY e.rel, e.{far}, e.{near} LIMIT ?"
        )
        params.append(limit)
        return [
            {
                "rel": r[0],
                "node": r[1],
                "kind": r[2],
                "name": r[3],
                "evidence": json.loads(r[4]) if r[4] else {},
                "via": r[5],
            }
            for r in self.store.con.execute(sql, params)
        ]

    def health(self) -> VaultHealth:
        """Graph-health figures (hubs, orphans, bridges, wanted pages...)."""
        return vault_health(self.store.con)

    def analyze(self) -> str:
        """Markdown graph-health report. Never raises."""
        try:
            return render_report(self.health(), self.stats())
        except Exception as exc:  # noqa: BLE001 -- contract: never raise
            return f"# VaultKG Analysis\n\nAnalysis failed: {exc}\n"


def normalize_node_id(raw: str) -> str:
    """Normalise a node id supplied from outside (a CLI argument, an MCP call).

    Agents echo ids back with backticks or quotes, and people type a note's
    path rather than its id, so ``wiki/X``, ``wiki/X.md`` and ``note:wiki/X.md``
    all name the same note.

    :param raw: The id as given.
    :return: A node id with one of the extractor's prefixes.
    :raises ValueError: If empty after stripping, or longer than 500 characters.
    """
    nid = raw.strip().strip("`'\"").strip()
    if not nid:
        raise ValueError("node_id must not be empty")
    if len(nid) > MAX_ID_LEN:
        raise ValueError(f"node_id must be at most {MAX_ID_LEN} characters, got {len(nid)}")
    if nid.startswith(_ID_PREFIXES):
        return nid
    path = nid.lstrip("/")
    return "note:" + (path if path.lower().endswith(".md") else path + ".md")
