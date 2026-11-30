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
