"""Documents and PDF in the shell (InterfaceUpdates, ticket 20261130-14, R7, R8): the sidebar on the
document pages, the document list as data, and documents as entries for identity pages."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pymupdf
import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector

NAMES = {
    "(2024-05-01) School trip (Escola Secundária) [Ana Costa] [Travel].pdf":
        "Escola Secundária. Visita de estudo, 1 de maio de 2024.",
    "(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf": "Águas do Vale. Fatura.",
    "scan_00001.pdf": "Nothing to say who wrote this.",
}  # fmt: skip


@pytest.fixture
def box(tmp_path: Path) -> Box:
    folder = tmp_path / "pdfs"
    folder.mkdir()
    for name, text in NAMES.items():
        document = pymupdf.open()
        document.new_page().insert_text((72, 72), text, fontname="helv")
        document.save(folder / name)
        document.close()
    made = Box.create(tmp_path / "Box", name="Our box")
    settings.save(made, {"documents.ocr": False, "documents.enrich": False})
    with made.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        master.add_person("Ana Costa")
        master.commit()
    PdfCollector().run(made, folder, {"workers": 1, "organized": True}, lambda step: None)
    return made


def _page(box: Box, relative: str) -> str:
    return (box.root / relative).read_text("utf-8")


def test_the_document_pages_carry_the_sidebar(box: Box) -> None:
    view = _page(box, "Documents/PDF/PDF.html")
    assert 'class="shell-nav"' in view and 'href="../../index.html"' in view
    assert re.search(r'href="PDF.html" aria-current="page"[^>]*data-section="pdf"', view)
    assert "/* The box's shell" in view and 'class="doc-filter"' in view  # its own controls stay
    author = _page(box, "Documents/PDF/2024/Águas do Vale/Águas do Vale.html")
    assert 'class="shell-nav"' in author and 'href="../../../../index.html"' in author
    unrecognized = _page(box, "Documents/PDF/Unrecognized/Unrecognized.html")
    assert 'class="shell-nav"' in unrecognized


# --- The document list as data (T02) --------------------------------------------------------------


def test_every_document_is_in_the_pieces_and_the_first_are_in_the_page(box: Box) -> None:
    piece = box.root / "Documents/PDF/.data/documents-1.js"
    rows = json.loads(piece.read_text("utf-8")[len("Caixa.piece(") : -3])["rows"]
    assert len(rows) == len(NAMES)
    water = next(r for r in rows if r["t"] == "Water bill")
    assert water["y"] == "2024" and "agua" in water["w"] and water["h"].endswith(".pdf")
    view = _page(box, "Documents/PDF/PDF.html")
    assert "data-pieces='[\".data/documents-1.js\"]'" in view
    first = re.search(r'<ul class="first">(.*?)</ul>', view, re.S)
    assert first and first.group(1).count('class="entry-doc"') == len(NAMES)


def test_the_pieces_go_with_a_reset(box: Box) -> None:
    from caixa.reset import reset_box

    reset_box(box)
    assert not (box.root / "Documents/PDF/.data/documents-1.js").exists()


# --- Documents as entries for identity pages (T03) ------------------------------------------------


def test_an_identitys_documents_are_entries_for_its_page(box: Box) -> None:
    from urllib.parse import unquote

    from caixa.documents.entries import entries
    from caixa.shell.identities import page_of

    with box.master() as master:
        ana = master.person_id("Ana Costa")
        school = master.person_id("Escola Secundária")
        maria = master.person_id("Maria Costa")
    named = entries(box, ana, page_of("Ana Costa"))
    assert [(e["role"], e["source"], e["day"]) for e in named] == [("named", "PDF", "2024-05-01")]
    card = named[0]["html"]
    assert "School trip" in card and "names them" in card
    href = re.search(r'class="open-document" href="([^"]+)"', card)
    assert href, card
    target = (box.root / "People" / "Ana Costa" / unquote(href.group(1))).resolve()
    assert target.is_file() and target.suffix == ".pdf"
    assert [e["role"] for e in entries(box, school, page_of("Escola Secundária"))] == ["author"]
    assert entries(box, maria, page_of("Maria Costa")) == []
