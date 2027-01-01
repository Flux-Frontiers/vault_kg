"""Open Knowledge Format vaults: typed links written as paths, and note status."""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner
from kg_utils.specs import EdgeSpec, NodeSpec
from kg_utils.testing import HashEmbedder

from vaultkg.cli import cli
from vaultkg.extractor import VaultExtractor
from vaultkg.module import DEPRECATED_FACTOR, VaultKG
from vaultkg.parse import parse_note

OLD = "note:wiki/concepts/Daily Batch Table.md"
NEW = "note:wiki/concepts/Partitioned Table.md"
RUN = "note:wiki/entities/Cloud Run.md"

NOTES = {
    "index.md": '---\nokf_version: "0.3"\n---\n# Root index\n',
    "wiki/concepts/index.md": "# Concepts\n",
    "wiki/concepts/Daily Batch Table.md": """---
title: Daily Batch Table
type: concept
status: Deprecated
superseded_by: "/wiki/concepts/Partitioned%20Table.md"
---
# Daily Batch Table

A nightly batch job appends every export to one unpartitioned table.

## Nightly batch job

The nightly batch job reloads the unpartitioned table.
""",
    "wiki/concepts/Partitioned Table.md": """---
status: stable
x-kc-extends:
  - "/wiki/entities/Cloud Run.md"
  - "../entities/Cloud Run.md#Scaling"
x-kc-supersedes: "/wiki/concepts/Daily Batch Table.md"
x-kc-complements: ["Cloud Run", "https://example.com/x.md", "[[index]]"]
contradicts: "[batch](Daily%20Batch%20Table.md)"
extends: "an earlier idea, in prose"
cover: "/wiki/entities/Cloud Run.md"
---
# Partitioned Table

Rows are divided by day. See [the root](/index.md).
""",
    "wiki/entities/Cloud Run.md": "---\nstatus: in-progress\n---\n# Cloud Run\n\n## Scaling\n\nZero.\n",
}


@pytest.fixture
def okf(tmp_path: Path) -> Path:
    for rel, text in NOTES.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return tmp_path


@pytest.fixture
def built(okf: Path):
    kg = VaultKG(okf)
    kg._embedder = HashEmbedder()
    kg.build(wipe=True)
    yield kg
    kg.close()


def _edges(vault: Path) -> set[tuple[str, str, str]]:
    return {
        (e.source_id, e.relation, e.target_id)
        for e in VaultExtractor(vault).extract()
        if isinstance(e, EdgeSpec)
    }


def test_path_keys_become_typed_edges(okf: Path) -> None:
    typed = {e for e in _edges(okf) if e[1] not in ("CONTAINS", "LINKS_TO")}
    assert typed == {
        (OLD, "SUPERSEDED_BY", NEW),
        (NEW, "SUPERSEDES", OLD),
        (NEW, "EXTENDS", RUN),
        (NEW, "EXTENDS", "heading:wiki/entities/Cloud Run.md#scaling"),
        (NEW, "COMPLEMENTS", RUN),  # a bare name under x-kc-
        (NEW, "COMPLEMENTS", "note:wiki/concepts/index.md"),  # a wikilink still works
        (NEW, "CONTRADICTS", OLD),  # a Markdown link under an unprefixed key
    }


def test_leading_slash_is_the_vault_root(okf: Path) -> None:
    # wiki/concepts/index.md sits next to the linking note and must not win.
    edges = _edges(okf)
    assert (NEW, "LINKS_TO", "note:index.md") in edges
    assert (NEW, "LINKS_TO", "note:wiki/concepts/index.md") not in edges


def test_unresolved_path_is_a_wanted_page(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text('---\nsuperseded_by: "/gone.md"\n---\n', encoding="utf-8")
    assert _edges(tmp_path) == {("note:a.md", "SUPERSEDED_BY", "missing:gone.md")}


def test_unquoted_wikilink_under_okf_key_is_one_link() -> None:
    (link,) = parse_note("---\nx-kc-extends: [[Search]]\n---\n").links
    assert (link.target, link.relation, link.markdown) == ("Search", "EXTENDS", False)


def test_status_on_notes_and_sections(okf: Path) -> None:
    meta = {n.node_id: n.metadata for n in VaultExtractor(okf).extract() if isinstance(n, NodeSpec)}
    assert meta[OLD]["status"] == "deprecated"
    assert meta["heading:wiki/concepts/Daily Batch Table.md#nightly-batch-job"]["status"] == (
        "deprecated"
    )
    assert meta[RUN]["status"] == "in-progress"
    assert "status" not in meta["note:index.md"]


@pytest.mark.parametrize("method", ["query", "pack"])
def test_replacement_takes_the_deprecated_notes_place(built: VaultKG, method: str) -> None:
    res = getattr(built, method)("nightly batch job unpartitioned table", k=1)
    assert res.seeds == 1
    top = res.nodes[0]
    assert top["id"] == NEW and top["relevance"]["replaces"] == OLD
    old = next(n for n in res.nodes if n["metadata"].get("status") == "deprecated")
    assert old["relevance"]["status_factor"] == DEPRECATED_FACTOR
    assert old["relevance"]["semantic"] == pytest.approx(
        top["relevance"]["semantic"] * DEPRECATED_FACTOR
    )


@pytest.mark.parametrize("method", ["query", "pack"])
def test_replacement_survives_the_node_cap(built: VaultKG, method: str) -> None:
    res = getattr(built, method)("nightly batch job unpartitioned table", k=1, max_nodes=1)
    assert [n["id"] for n in res.nodes] == [NEW]
    assert res.returned_nodes == 1 and res.edges == []


def test_deprecated_note_is_still_found_without_expansion(built: VaultKG) -> None:
    res = built.query("nightly batch job unpartitioned table", k=1, hop=0)
    assert [n["metadata"]["status"] for n in res.nodes] == ["deprecated"]


def test_node_cap_is_still_validated(built: VaultKG) -> None:
    with pytest.raises(ValueError, match="max_nodes"):
        built.query("table", max_nodes=501)


@pytest.mark.parametrize("method", ["query", "pack"])
def test_other_statuses_leave_ranking_alone(okf: Path, method: str) -> None:
    def ranking(status: str) -> list[tuple[str, float]]:
        old = okf / "wiki/concepts/Daily Batch Table.md"
        text = NOTES["wiki/concepts/Daily Batch Table.md"]
        old.write_text(text.replace("status: Deprecated\n", status), encoding="utf-8")
        with VaultKG(okf) as kg:
            kg._embedder = HashEmbedder()
            kg.build(wipe=True)
            nodes = getattr(kg, method)("nightly batch job unpartitioned table").nodes
        assert not any({"status_factor", "replaces"} & n["relevance"].keys() for n in nodes)
        return [(n["id"], n["relevance"]["semantic"]) for n in nodes]

    # A comment, not a deleted line: the line number is part of the embedded text.
    assert ranking("status: archived\n") == ranking("# no status\n")


def test_cli_query_marks_status(built: VaultKG, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("vaultkg.cli._open", lambda _vault: built)
    r = CliRunner().invoke(cli, ["query", "-k", "1", "nightly batch job unpartitioned table"])
    assert r.exit_code == 0, r.output
    assert f"{NEW}  (replaces {OLD})" in r.output and "(deprecated)" in r.output


def test_pack_gives_a_fetched_replacement_its_text(built: VaultKG) -> None:
    # The seed is a section of the old note, so one hop does not reach the new one.
    q = "nightly batch job unpartitioned table"
    seed = built.query(q, k=1, hop=0).nodes[0]
    assert seed["kind"] == "heading"
    top = built.pack(q, k=1).nodes[0]
    assert top["id"] == NEW and "Rows are divided by day." in top["snippet"]["text"]

    path = built.repo_root / "wiki/concepts/Partitioned Table.md"
    path.write_text("# Rewritten since the build\n", encoding="utf-8")
    assert "snippet" not in built.pack(q, k=1).nodes[0]


@pytest.mark.parametrize("target", ["/gone.md", "/wiki/concepts/Older.md"])
def test_no_promotion_to_a_missing_or_deprecated_note(okf: Path, target: str) -> None:
    text = NOTES["wiki/concepts/Daily Batch Table.md"]
    (okf / "wiki/concepts/Daily Batch Table.md").write_text(
        text.replace("/wiki/concepts/Partitioned%20Table.md", target), encoding="utf-8"
    )
    (okf / "wiki/concepts/Older.md").write_text(
        "---\nstatus: deprecated\n---\n# Older\n", encoding="utf-8"
    )
    (okf / "wiki/concepts/Partitioned Table.md").unlink()
    with VaultKG(okf) as kg:
        kg._embedder = HashEmbedder()
        kg.build(wipe=True)
        nodes = kg.query("nightly batch job unpartitioned table", k=1).nodes
    assert nodes and not any("replaces" in n["relevance"] for n in nodes)
