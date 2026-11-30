"""Find (InterfaceUpdates, ticket 20261130-18, R11): the find index, written in pieces by first
letter at the box's root, and the find box on every page."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import unquote

import pymupdf
import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector

TRIP = "(2024-05-01) School trip (Escola Secundária) [Ana Costa] [Travel].pdf"


@pytest.fixture
def box(tmp_path: Path) -> Box:
    folder = tmp_path / "pdfs"
    folder.mkdir()
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Escola Secundária. Visita de estudo.", fontname="helv")
    document.save(folder / TRIP)
    document.close()
    made = Box.create(tmp_path / "Box", name="Our box")
    settings.save(made, {"documents.ocr": False, "documents.enrich": False})
    with made.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        ana = master.add_person("Ana Costa")
        master.add_alias(ana, "Aninhas", "name")
        master.commit()
    PdfCollector().run(made, folder, {"workers": 1, "organized": True}, lambda step: None)
    from caixa.shell.draw import draw_shell

    draw_shell(made)
    return made


def _rows(box: Box, relative: str) -> list[dict]:
    text = (box.root / relative).read_text("utf-8")
    return json.loads(text[len("Caixa.piece(") : -3])["rows"]


def _letter(box: Box, letter: str) -> list[dict]:
    manifest = {row["l"]: row["p"] for row in _rows(box, ".data/find-1.js")}
    return [row for piece in manifest.get(letter, []) for row in _rows(box, piece)]


def test_the_manifest_names_each_letters_pieces(box: Box) -> None:
    manifest = {row["l"]: row["p"] for row in _rows(box, ".data/find-1.js")}
    assert manifest["a"] == [".data/find-a-1.js"]
    assert all((box.root / p).is_file() for pieces in manifest.values() for p in pieces)


def test_an_identity_is_under_each_of_its_words_letters(box: Box) -> None:
    for letter in ("a", "c"):
        ana = next(r for r in _letter(box, letter) if r["n"] == "Ana Costa")
        assert (ana["k"], ana["h"]) == ("identity", "People/Ana%20Costa/Ana%20Costa.html")
    assert any(r["n"] == "Ana Costa" for r in _letter(box, "a"))  # and by her other name, Aninhas
    assert not any(r["n"] == "Maria Costa" for r in _letter(box, "m"))  # the box is hers


def test_documents_and_tags_are_found(box: Box) -> None:
    trip = next(r for r in _letter(box, "s") if r["n"] == "School trip")
    assert trip["k"] == "document" and trip["h"].endswith(".pdf") and "2024" in trip["s"]
    assert (box.root / unquote(trip["h"])).is_file()
    assert any(r["k"] == "tag" and r["n"] == "Travel" for r in _letter(box, "t"))
    assert any(r["n"] == "School trip" for r in _letter(box, "t"))  # by its tag too


def test_the_find_index_goes_with_a_reset(box: Box) -> None:
    from caixa.reset import reset_box

    reset_box(box)
    assert not (box.root / ".data" / "find-1.js").exists()



# --- The find box (T02) ---------------------------------------------------------------------------


def _find_box(page: str) -> re.Match[str] | None:
    return re.search(r'<form class="shell-find" role="search" data-home="([^"]*)" hidden>', page)


def test_the_find_box_is_on_every_page(box: Box) -> None:
    for relative, home in (
        ("index.html", "index.html"),
        ("People/People.html", "../index.html"),
        ("People/Ana Costa/Ana Costa.html", "../../index.html"),
        ("Documents/PDF/PDF.html", "../../index.html"),
    ):
        found = _find_box((box.root / relative).read_text("utf-8"))
        assert found and found.group(1) == home, relative

