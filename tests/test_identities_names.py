"""Found names: their best matches, the decisions, the service and the CLI (InterfaceUpdates, ticket
20261130-05)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from organized_family import OrganizedFamily, build_organized, respond
from stub_server import StubServer

NOW = datetime(2026, 11, 30, tzinfo=timezone.utc).isoformat()
LETTER = "(2023-11-05) Letter from João [Family].pdf"


@pytest.fixture
def read_box(tmp_path: Path) -> Iterator[Box]:
    """The organized fixtures, read by the stand-in model: `João Costa` waits as a found author."""
    family: OrganizedFamily = build_organized(tmp_path / "organized")
    server = StubServer()
    server.respond = respond
    box = Box.create(tmp_path / "Box", name="Our box")
    with box.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        master.commit()
    settings.save(box, {
        "documents.ocr": False, "documents.enrich": True, "summaries.provider": "endpoint",
        "summaries.endpoint": server.endpoint, "summaries.model": "stand-in",
    })  # fmt: skip
    PdfCollector().run(box, family.root, {"workers": 1, "organized": True}, lambda step: None)
    yield box
    server.close()


def _tag(box: Box, name: str) -> int:
    from caixa.identities import fold

    with box.master() as master:
        cursor = master.connection.execute(
            "INSERT INTO found_names (name, normalized, source, created_at) "
            "VALUES (?, ?, 'filename_tag', ?)",
            (name, fold(name), NOW),
        )
        master.commit()
        return int(cursor.lastrowid or 0)


def _names(box: Box, **options: Any) -> dict[str, dict[str, Any]]:
    from caixa.identities.names import list_names

    with box.master() as master:
        return {n["name"]: n for n in list_names(master, **options)}


def _id(box: Box, name: str) -> int:
    return int(_names(box, status=None)[name]["id"])


# --- Found names, their best matches and the decisions (T01) -------------------------------------


def test_the_pending_names_with_their_counts(read_box: Box) -> None:
    joao = _names(read_box)["João Costa"]
    assert (joao["source"], joao["status"], joao["items"], joao["best"]) == (
        "author", "pending", 1, None
    )  # fmt: skip


def test_a_close_identity_is_offered(read_box: Box) -> None:
    with read_box.master() as master:
        identity = master.add_person("João Pedro Costa")
        master.commit()
    best = _names(read_box)["João Costa"]["best"]
    assert (best["person_id"], best["name"], best["reason"]) == (
        identity, "João Pedro Costa", "close to it"
    )  # fmt: skip


def test_a_company_suffix_is_set_aside(read_box: Box) -> None:
    _tag(read_box, "Banco Atlântico SA")
    best = _names(read_box)["Banco Atlântico SA"]["best"]
    assert (best["name"], best["reason"]) == ("Banco Atlântico", "the same name without “SA”")


def test_the_owner_is_never_offered_for_a_tag(read_box: Box) -> None:
    _tag(read_box, "Maria")
    assert _names(read_box)["Maria"]["best"] is None


def test_deciding_new_tag_and_undo(read_box: Box) -> None:
    from caixa.documents.pages import draw_documents
    from caixa.identities.names import decide_new, decide_tag, decide_undo

    found = _id(read_box, "João Costa")
    with read_box.master() as master:
        decide_new(read_box, master, found, "person")
        master.commit()
        kinds = {p.name: p.kind for p in master.people()}
    assert kinds["João Costa"] == "person"
    assert _names(read_box, status=None)["João Costa"]["status"] == "matched"
    with read_box.master() as master:
        decide_undo(master, found)
        decide_tag(master, found)
        master.commit()
    draw_documents(read_box)  # a name kept as a tag is not offered again
    assert _names(read_box, status=None)["João Costa"]["status"] == "tag"
    assert "João Costa" not in _names(read_box)


def test_matching_a_tag_makes_it_one_of_the_identitys_names(read_box: Box) -> None:
    from caixa.documents.people import match
    from caixa.identities.names import decide_match

    found = _tag(read_box, "Banco Atlântico SA")
    with read_box.master() as master:
        bank = match(master, "Banco Atlântico")
        assert bank is not None
        decide_match(read_box, master, found, bank)
        master.commit()
        assert match(master, "Banco Atlântico SA") == bank
    assert _names(read_box, status=None)["Banco Atlântico SA"]["status"] == "matched"
