"""PDF authors as names found for identities (InterfaceUpdates, ticket 20261202-02, D23-D25): no
author gets an identity of its own; every one waits as a found name until it is matched."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from organized_family import OrganizedFamily, build_organized, respond
from stub_server import StubServer

ORGANIZED_AUTHORS = {"Águas do Vale", "Banco Atlântico", "Energia do Norte", "Seguradora Horizonte"}


@pytest.fixture
def organized(tmp_path: Path) -> OrganizedFamily:
    return build_organized(tmp_path / "organized")


def _import(family: OrganizedFamily, box: Box, **more: Any) -> Box:
    settings.save(box, {"documents.ocr": False, "documents.enrich": False, **more})
    PdfCollector().run(box, family.root, {"workers": 1, "organized": True}, lambda step: None)
    return box


def _box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "Box", name="Our box")


def _identities(box: Box) -> dict[str, str]:
    with box.master() as master:
        return {p.name: p.kind for p in master.people()}


def _authors(box: Box) -> dict[str, Any]:
    with box.master() as master:
        return {
            str(r["name"]): r["person_id"]
            for r in master.connection.execute("SELECT name, person_id FROM authors")
        }


def _found(box: Box) -> dict[str, tuple[str, int]]:
    with box.master() as master:
        return {
            str(r["name"]): (str(r["status"]), int(r["items"]))
            for r in master.connection.execute(
                "SELECT f.name, f.status, COUNT(i.item_id) AS items FROM found_names f "
                "LEFT JOIN found_name_items i ON i.found_name_id = f.id "
                "WHERE f.source = 'author' GROUP BY f.id"
            )
        }


# --- Authors wait as found names; nothing is created for them (T01) --------------------------------


def _match_all(box: Box) -> dict[str, int]:
    """The owner's way of settling the owner's authors: make each identity, match the name to it."""
    from caixa.identities.authors import match

    made: dict[str, int] = {}
    with box.master() as master:
        for name in sorted(ORGANIZED_AUTHORS):
            row = master.connection.execute(
                "SELECT id FROM found_names WHERE source = 'author' AND name = ?", (name,)
            ).fetchone()
            made[name] = master.add_person(name)
            match(box, master, int(row[0]), made[name])
        master.commit()
    return made


def test_the_owners_authors_wait_as_found_names(organized: OrganizedFamily, tmp_path: Path) -> None:
    box = _import(organized, _box(tmp_path))
    assert not ORGANIZED_AUTHORS & set(_identities(box))  # no identity is made for a name
    found = _found(box)
    assert {name: found[name][0] for name in ORGANIZED_AUTHORS} == {
        name: "pending" for name in ORGANIZED_AUTHORS
    }
    assert all(found[name][1] >= 1 for name in ORGANIZED_AUTHORS)
    authors = _authors(box)
    assert all(authors[name] is None for name in ORGANIZED_AUTHORS)


def test_an_identity_already_in_the_box_is_used(organized: OrganizedFamily, tmp_path: Path) -> None:
    box = _box(tmp_path)
    with box.master() as master:
        bank = master.add_person("Banco Atlântico")
        master.commit()
    _import(organized, box)
    assert _authors(box)["Banco Atlântico"] == bank
    assert _identities(box)["Banco Atlântico"] == "person"  # theirs, as it was: not duplicated


def test_the_documents_are_linked_once_the_owner_matches(
    organized: OrganizedFamily, tmp_path: Path
) -> None:
    box = _import(organized, _box(tmp_path))
    with box.master() as master:
        before = master.connection.execute(
            "SELECT COUNT(*) FROM item_people WHERE role = 'author'"
        ).fetchone()[0]
    assert before == 0  # a found name has no identity to link to
    _match_all(box)
    from caixa.documents.pages import draw_documents

    draw_documents(box)  # drawing the pages links each document to its author's identity
    with box.master() as master:
        links = {
            (str(r[0]), str(r[1]))
            for r in master.connection.execute(
                "SELECT p.name, ip.role FROM item_people ip JOIN people p ON p.id = ip.person_id"
            )
        }
    assert {(name, "author") for name in ORGANIZED_AUTHORS} <= links


@pytest.fixture
def read_box(organized: OrganizedFamily, tmp_path: Path) -> Iterator[Box]:
    server = StubServer()
    server.respond = respond
    box = _import(organized, _box(tmp_path), **{
        "documents.enrich": True, "summaries.provider": "endpoint",
        "summaries.endpoint": server.endpoint, "summaries.model": "stand-in",
    })  # fmt: skip
    yield box
    server.close()


def test_the_models_author_waits_as_a_found_name(read_box: Box) -> None:
    found = _found(read_box)
    assert found.get("João Costa") == ("pending", 1)  # the letter, whose name has no author
    assert _authors(read_box)["João Costa"] is None
    assert "João Costa" not in _identities(read_box)
    assert ORGANIZED_AUTHORS <= set(found)  # the organized names wait the same way


# --- Matching an author to an identity (T02) ------------------------------------------------------

PDF = "Documents/PDF"


def _found_id(box: Box, name: str) -> int:
    with box.master() as master:
        row = master.connection.execute(
            "SELECT id FROM found_names WHERE source = 'author' AND name = ?", (name,)
        ).fetchone()
    return int(row[0])


def _path(box: Box, original: str) -> str:
    with box.master() as master:
        row = master.connection.execute(
            "SELECT i.file_path FROM documents d JOIN items i ON i.id = d.item_id "
            "WHERE d.original_filename = ?",
            (original,),
        ).fetchone()
    return str(row[0])


def test_matching_an_author_links_and_files_its_documents(read_box: Box) -> None:
    from caixa.documents import records
    from caixa.documents.pages import draw_documents
    from caixa.documents.people import match as person_of
    from caixa.identities.authors import match

    letter = "(2023-11-05) Letter from João [Family].pdf"
    with read_box.master() as master:
        joao = master.add_person("João Pedro Costa")
        moves = match(read_box, master, _found_id(read_box, "João Costa"), joao)
        master.commit()
    assert (
        moves  # the folder follows the identity's name; the owner's name has no author to rewrite
    )
    assert _path(read_box, letter) == f"{PDF}/2023/João Pedro Costa/{letter}"
    assert (read_box.root / _path(read_box, letter)).is_file()
    draw_documents(read_box)
    assert _found(read_box)["João Costa"] == ("matched", 1)
    with read_box.master() as master:
        role = master.connection.execute(
            "SELECT role FROM item_people WHERE person_id = ?", (joao,)
        ).fetchone()
        assert role is not None and role[0] == "author"
        # the next document the model says João Costa wrote is theirs by itself
        assert person_of(master, "João Costa") == joao
        author = records.find_author(master, "João Costa")
        row = master.connection.execute("SELECT person_id FROM authors WHERE id = ?", (author,))
        assert row.fetchone()[0] == joao


def test_renaming_an_author_keeps_the_owners_names(
    organized: OrganizedFamily, tmp_path: Path
) -> None:
    from caixa.documents import authors, records

    box = _import(organized, _box(tmp_path))
    _match_all(box)
    statement = "(2024-03) Statement (Banco Atlântico) [Banking] [Joint].pdf"
    with box.master() as master:
        authors.rename(box, master, records.find_author(master, "Banco Atlântico"), "Atlantic Bank")
        master.commit()
    renamed = "(2024-03) Statement (Atlantic Bank) [Banking] [Joint].pdf"
    assert _path(box, statement) == f"{PDF}/2024/Atlantic Bank/{renamed}"


# --- An identity's rename or merge refiles its authors (T03) -------------------------------------


@pytest.fixture
def service(organized: OrganizedFamily, tmp_path: Path) -> Iterator[Any]:
    from caixa.service import Service

    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    made.call("settings.set", {"values": {"documents.ocr": False, "documents.enrich": False}})
    job = made.import_start("pdf", str(organized.root), {"organized": True})
    done = made.wait(job["id"], 120)
    assert done["status"] == "done", done["error"]
    _match_all(Box.open(tmp_path / "Box"))  # the owner has matched the names to identities
    yield made
    made.close()


def _person_id(service: Any, name: str) -> int:
    return next(p["id"] for p in service.call("people.list", {})["people"] if p["name"] == name)


STATEMENT = "(2024-03) Statement (Banco Atlântico) [Banking] [Joint].pdf"


def test_renaming_an_identity_refiles_its_documents(service: Any, tmp_path: Path) -> None:
    box = Box.open(tmp_path / "Box")
    service.call("people.rename", {"person": _person_id(service, "Banco Atlântico"),
                                   "name": "Atlantic Bank"})  # fmt: skip
    renamed = "(2024-03) Statement (Atlantic Bank) [Banking] [Joint].pdf"
    assert _path(box, STATEMENT) == f"{PDF}/2024/Atlantic Bank/{renamed}"
    assert (box.root / _path(box, STATEMENT)).is_file()


def test_merging_identities_refiles_and_keeps_the_link(service: Any, tmp_path: Path) -> None:
    box = Box.open(tmp_path / "Box")
    with box.master() as master:
        group = master.add_person("Grupo Atlântico")
        master.commit()
    service.call("people.merge", {"source": _person_id(service, "Banco Atlântico"),
                                  "target": group})  # fmt: skip
    assert _authors(box).get("Grupo Atlântico") == group
    assert _path(box, STATEMENT).startswith(f"{PDF}/2024/Grupo Atlântico/")
