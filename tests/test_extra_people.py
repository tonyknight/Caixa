"""What Caixa tells Chattr of identities the conversations do not show (InterfaceUpdates, ticket
20261202-03): identities that have documents, and the PDF names nobody has matched."""

from __future__ import annotations

from pathlib import Path

import pytest

from caixa import dashboard, settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.documents.pages import draw_documents
from caixa.documents.people import extra_people, identity_documents, person_links
from caixa.identities.authors import match
from organized_family import OrganizedFamily, build_organized

NAMES = {"Águas do Vale", "Banco Atlântico", "Energia do Norte", "Seguradora Horizonte"}


@pytest.fixture
def box(tmp_path: Path) -> Box:
    family: OrganizedFamily = build_organized(tmp_path / "organized")
    made = Box.create(tmp_path / "Box", name="Our box")
    with made.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        master.commit()
    settings.save(made, {"documents.ocr": False, "documents.enrich": False})
    PdfCollector().run(made, family.root, {"workers": 1, "organized": True}, lambda step: None)
    return made


def _match(box: Box, name: str) -> int:
    with box.master() as master:
        found = master.connection.execute(
            "SELECT id FROM found_names WHERE source = 'author' AND name = ?", (name,)
        ).fetchone()[0]
        person = master.add_person(name)
        match(box, master, int(found), person)
        master.commit()
    draw_documents(box)
    return person


def test_an_unmatched_pdf_name_is_told_as_a_pdf_handle(box: Box) -> None:
    told = {p["title"]: p for p in extra_people(box)}
    assert NAMES <= set(told)
    assert told["Banco Atlântico"]["handles"] == [{"service": "PDF", "identifier": "Banco Atlântico"}]


def test_its_documents_are_on_its_page_and_counted(box: Box) -> None:
    links = person_links(box)
    said = identity_documents(box)
    assert NAMES <= set(links) and NAMES <= set(said)
    for name in NAMES:
        assert said[name]["items"] == len(links[name][0]["links"]) >= 1
        assert said[name]["first"] <= said[name]["last"]


def test_a_matched_name_is_an_identity_without_handles(box: Box) -> None:
    bank = _match(box, "Banco Atlântico")
    told = {p["title"]: p for p in extra_people(box)}
    assert not told["Banco Atlântico"].get("handles")
    assert "Banco Atlântico" in identity_documents(box)
    assert sum(1 for p in extra_people(box) if p["title"] == "Banco Atlântico") == 1
    assert bank


def test_the_owner_is_never_told(box: Box) -> None:
    assert "Maria Costa" not in {p["title"] for p in extra_people(box)}
    assert "Maria Costa" not in identity_documents(box)


def test_an_identity_with_nothing_is_not_told(box: Box) -> None:
    with box.master() as master:
        master.add_person("Nobody Yet")
        master.commit()
    assert "Nobody Yet" not in {p["title"] for p in extra_people(box)}


def test_the_dashboard_hands_them_to_the_index(box: Box) -> None:
    told = dashboard.overview(box)
    assert NAMES <= {p["title"] for p in told["extra_people"]}
    assert NAMES <= set(told["identity_documents"])


def test_linking_the_documents_for_a_drawing_leaves_nothing_waiting(box: Box) -> None:
    """The pages job links the documents first, so one Update draws a match, and the change that
    linking makes is not left waiting for another."""
    from caixa.documents.people import link_documents

    with box.master() as master:
        found = master.connection.execute(
            "SELECT id FROM found_names WHERE source = 'author' AND name = 'Banco Atlântico'"
        ).fetchone()[0]
        person = master.add_person("Banco Atlântico")
        match(box, master, int(found), person)
        master.commit()
    work = box.work_dir("chattr") / "Database"
    work.mkdir(parents=True, exist_ok=True)
    (work / "chattr.sqlite").touch()  # (the box has person pages)
    assert link_documents(box, announce=False) == {person}
    assert box.pending()["changes"] == 0
    assert "Banco Atlântico" in identity_documents(box)
