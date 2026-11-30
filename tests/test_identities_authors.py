"""PDF authors as identities (InterfaceUpdates, ticket 20261130-03, D8): authors from the owner's
organized file names are identities at once, the model's wait as found names until matched."""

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


# --- Authors get identities, or wait as found names (T01) -----------------------------------------


def test_the_owners_authors_are_identities_at_once(
    organized: OrganizedFamily, tmp_path: Path
) -> None:
    box = _import(organized, _box(tmp_path))
    identities = _identities(box)
    assert {name: identities.get(name) for name in ORGANIZED_AUTHORS} == {
        name: "business" for name in ORGANIZED_AUTHORS
    }
    authors = _authors(box)
    assert all(authors[name] is not None for name in ORGANIZED_AUTHORS)
    assert _found(box) == {}  # nothing waits: every author came from the owner's names


def test_an_identity_already_in_the_box_is_used(organized: OrganizedFamily, tmp_path: Path) -> None:
    box = _box(tmp_path)
    with box.master() as master:
        bank = master.add_person("Banco Atlântico")
        master.commit()
    _import(organized, box)
    assert _authors(box)["Banco Atlântico"] == bank
    assert _identities(box)["Banco Atlântico"] == "person"  # theirs, as it was: not duplicated


def test_the_documents_are_linked_to_their_identity(
    organized: OrganizedFamily, tmp_path: Path
) -> None:
    box = _import(organized, _box(tmp_path))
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
    assert not ORGANIZED_AUTHORS & set(found)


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
