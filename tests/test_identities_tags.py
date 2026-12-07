"""Tags in file names linked to identities (InterfaceUpdates, ticket 20261130-04): a tag that names
an identity links the document to it as `named`; any other waits as a found name."""

from __future__ import annotations

from pathlib import Path

import pymupdf as fitz
import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector

TRIP = "(2024-05-01) School trip (Escola Secundária) [Ana Costa] [Travel].pdf"


def _pdf(path: Path, text: str) -> None:
    document = fitz.open()
    document.new_page().insert_text((72, 72), text, fontname="helv")
    document.save(path)
    document.close()


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    made = tmp_path / "pdfs"
    made.mkdir()
    _pdf(made / TRIP, "Escola Secundária. Visita de estudo, 1 de maio de 2024.")
    return made


def _box(tmp_path: Path, *people: str, owner: str = "Maria Costa") -> Box:
    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"documents.ocr": False, "documents.enrich": False})
    with box.master() as master:
        master.add_person(owner, is_owner=True)
        for name in people:
            master.add_person(name)
        master.commit()
    return box


def _import(box: Box, folder: Path) -> None:
    PdfCollector().run(box, folder, {"workers": 1, "organized": True}, lambda step: None)


def _named(box: Box) -> set[str]:
    with box.master() as master:
        return {
            str(r[0])
            for r in master.connection.execute(
                "SELECT p.name FROM item_people ip JOIN people p ON p.id = ip.person_id "
                "WHERE ip.role = 'named'"
            )
        }


def _tags(box: Box) -> dict[str, tuple[str, int]]:
    with box.master() as master:
        return {
            str(r[0]): (str(r[1]), int(r[2]))
            for r in master.connection.execute(
                "SELECT f.name, f.status, COUNT(i.item_id) FROM found_names f "
                "LEFT JOIN found_name_items i ON i.found_name_id = f.id "
                "WHERE f.source = 'filename_tag' GROUP BY f.id"
            )
        }


def test_a_tag_naming_an_identity_links_it(tmp_path: Path, folder: Path) -> None:
    box = _box(tmp_path, "Ana Costa")
    _import(box, folder)
    assert _named(box) == {"Ana Costa"}
    assert _tags(box) == {"Travel": ("pending", 1)}  # Ana's tag is hers, not a name to match


def test_an_identity_made_later_picks_its_documents_up(tmp_path: Path, folder: Path) -> None:
    from caixa.documents.pages import draw_documents

    box = _box(tmp_path)
    _import(box, folder)
    assert _named(box) == set()
    assert _tags(box)["Ana Costa"] == ("pending", 1)
    with box.master() as master:
        master.add_person("Ana Costa")
        master.commit()
    draw_documents(box)
    assert _named(box) == {"Ana Costa"}
    assert _tags(box)["Ana Costa"] == ("matched", 1)


def test_the_owners_name_as_a_tag_links_nothing(tmp_path: Path, folder: Path) -> None:
    box = _box(tmp_path, owner="Ana Costa")
    _import(box, folder)
    assert _named(box) == set()
    assert "Ana Costa" not in _tags(box)


def test_a_tagged_identitys_page_lists_the_document(tmp_path: Path, folder: Path) -> None:
    from caixa.documents.people import person_links

    box = _box(tmp_path, "Ana Costa")
    _import(box, folder)
    links = person_links(box)["Ana Costa"][0]["links"]
    assert [(link["label"].endswith("School trip"), link["note"]) for link in links] == [
        (True, "names them")
    ]
