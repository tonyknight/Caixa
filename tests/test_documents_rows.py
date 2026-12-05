"""The PDF page as the documents view (InterfaceUpdates, ticket 20261202-04, R18): the documents are
rows, narrowed by the category of their identity; there are no author tiles and no author pages."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.documents.pages import draw_documents
from caixa.identities.authors import match
from organized_family import OrganizedFamily, build_organized

VIEW = "Documents/PDF/PDF.html"


@pytest.fixture
def box(tmp_path: Path) -> Box:
    """The organized family: Banco Atlântico is an identity in Business, Águas do Vale one with no
    category; the other authors wait as names."""
    family: OrganizedFamily = build_organized(tmp_path / "organized")
    made = Box.create(tmp_path / "Box", name="Our box")
    settings.save(made, {"documents.ocr": False, "documents.enrich": False})
    PdfCollector().run(made, family.root, {"workers": 1, "organized": True}, lambda step: None)
    with made.master() as master:
        for name, category in (("Banco Atlântico", "business"), ("Águas do Vale", None)):
            found = master.connection.execute(
                "SELECT id FROM found_names WHERE source = 'author' AND name = ?", (name,)
            ).fetchone()[0]
            person = master.add_person(name)
            match(made, master, int(found), person)
            if category:
                master.set_category([person], category)
        master.commit()
    draw_documents(made)
    return made


def _page(box: Box) -> str:
    return (box.root / VIEW).read_text(encoding="utf-8")


def _rows(text: str) -> list[dict[str, str]]:
    found = re.findall(r'<li class="drow"([^>]*)>', text)
    return [dict(re.findall(r'data-([a-z-]+)="([^"]*)"', attrs)) for attrs in found]


def _documents(box: Box) -> int:
    with box.master() as master:
        return int(master.connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0])


def test_the_documents_are_rows_and_there_are_no_author_tiles(box: Box) -> None:
    text = _page(box)
    assert 'class="tile"' not in text and "No authors match" not in text
    assert len(_rows(text)) == _documents(box)


def test_no_author_page_is_drawn_and_the_files_stay_filed(box: Box) -> None:
    pages = [p for p in (box.root / "Documents" / "PDF").rglob("*.html") if p.name != "PDF.html"]
    assert pages == []
    assert (box.root / "Documents" / "PDF" / "2024" / "Banco Atlântico").is_dir()  # filed as before


def test_a_row_has_the_category_of_its_identity(box: Box) -> None:
    by_author = {}
    for row in _rows(_page(box)):
        by_author.setdefault(row["identity"], set()).add(row["category"])
    assert by_author["Banco Atlântico"] == {"business"}
    assert by_author["Águas do Vale"] == {""}  # matched, not sorted yet: unassigned
    assert by_author["Seguradora Horizonte"] == {"unrecognized"}  # a name nobody has matched


def test_the_buttons_count_the_documents_they_show(box: Box) -> None:
    text = _page(box)
    counts = {
        key: int(n)
        for key, n in re.findall(r'data-group="([a-z]*)"[^>]*>[^<]*<span class="cnt">(\d+)</span>', text)
    }
    rows = _rows(text)
    assert counts["all"] == len(rows)
    for key in ("business", "unassigned", "unrecognized"):
        shown = [r for r in rows if r["category"] == ({"unassigned": ""}.get(key, key))]
        assert counts[key] == len(shown) >= 1, key
    assert counts["family"] == 0


def test_a_row_opens_the_pdf_and_links_its_identity(box: Box) -> None:
    text = _page(box)
    opens = re.findall(r'<a class="open-document" href="([^"]+)"', text)
    assert opens and all(h.endswith(".pdf") and not h.startswith(("/", "http")) for h in opens)
    assert not re.search(r'class="who"[^>]*href=', text)  # (no Chattr index here: nothing to link)


def test_every_link_in_the_page_lands(box: Box) -> None:
    from html.parser import HTMLParser
    from urllib.parse import unquote

    class Hrefs(HTMLParser):
        hrefs: list[str] = []

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            href = dict(attrs).get("href")
            if tag == "a" and href and not href.startswith(("#", "http", "/")):
                self.hrefs.append(href)

    parser = Hrefs()
    parser.hrefs = []
    parser.feed(_page(box))
    for href in parser.hrefs:
        assert ((box.root / "Documents" / "PDF") / unquote(href.split("#")[0])).resolve().exists(), href


def _synthetic(count: int) -> list[dict[str, Any]]:
    return [
        {
            "item_id": f"id{n}", "file_path": f"Documents/PDF/{2000 + n % 24}/Author {n % 40}/(d) t{n}.pdf",
            "date": f"{2000 + n % 24}-{1 + n % 12:02d}-{1 + n % 27:02d}", "title": f"Statement {n}",
            "author": f"Author {n % 40}", "type": "statement", "category": None,
            "summary": "A summary of the document that is long enough to weigh something " * 3,
            "original_filename": f"scan{n}.pdf", "pages": 2,
        }
        for n in range(count)
    ]


def test_a_long_list_keeps_its_first_screen_and_the_rest_goes_in_pieces(tmp_path: Path) -> None:
    from caixa.documents.view import FIRST_SCREEN, view_context, write_pieces

    documents = _synthetic(2500)
    tags = {d["item_id"]: ["Taxes", "2024"] for d in documents}
    identities = {f"Author {n}": {"category": ("family", "business", "")[n % 3], "matched": True}
                  for n in range(40)}  # fmt: skip
    context = view_context(documents, tags, identities)
    assert len(context["rows"]) == FIRST_SCREEN and context["total"] == 2500
    names = write_pieces(tmp_path, context["rest"])
    assert names and context["pieces"] == [f".data/{n}" for n in names]
    rows = []
    for name in names:
        text = (tmp_path / name).read_text(encoding="utf-8")
        assert len(text.encode()) <= 2 * 1024 * 1024
        rows += json.loads(text[len("Caixa.piece(") : text.rindex(")")])["rows"]
    assert len(rows) == 2500 - FIRST_SCREEN
    assert all(r.startswith('<li class="drow"') for r in rows)  # (each row is its own markup)


def test_two_thousand_documents_keep_the_page_small(tmp_path: Path) -> None:
    sys_path = str(Path(__file__).resolve().parent)
    import sys

    sys.path.insert(0, sys_path)
    from bigdocs import build

    box = build(tmp_path, 2000)
    page = box.root / VIEW
    assert page.stat().st_size < 300 * 1024
    text = page.read_text(encoding="utf-8")
    assert len(_rows(text)) == 60  # the first screen; the rest is beside the page
    pieces = sorted((page.parent / ".data").glob("documents-*.js"))
    assert pieces and all(p.stat().st_size <= 2 * 1024 * 1024 for p in pieces)
    inside = sum(p.read_text(encoding="utf-8").count('<li class=\\"drow\\"') for p in pieces)
    assert inside == 2000 - 60
    assert 'class="tile"' not in text
    names = re.search(r'data-pieces="([^"]*)"', text)
    assert names and all(f".data/{p.name}" in names.group(1) for p in pieces)


def test_a_row_says_where_its_identity_is_sorted(box: Box) -> None:
    """Under the identity's name, its category, and "Category/Subcategory" when it is in one."""
    with box.master() as master:
        vendor = master.add_subcategory("business", None, "Vendor")
        person = master.connection.execute("SELECT id FROM people WHERE name = 'Banco Atlântico'").fetchone()[0]
        master.set_category([person], "business", vendor)
        master.commit()
    draw_documents(box)
    page = _page(box)
    paths = {}
    for body in page.split('<li class="drow"')[1:]:
        who = re.search(r'data-identity="([^"]*)"', body).group(1)
        paths[who] = re.search(r'<small class="path">([^<]*)</small>', body).group(1)
    assert paths["Banco Atlântico"] == "Business/Vendor"
    assert paths["Águas do Vale"] == "Unassigned"  # matched, not sorted yet
    assert paths["Seguradora Horizonte"] == "Unrecognized"  # a name nobody has matched


def test_each_row_has_a_box_to_choose_it_and_the_page_has_a_search_and_select_all(box: Box) -> None:
    text = _page(box)
    assert len(re.findall(r'<input type="checkbox" class="pick"', text)) == len(_rows(text))
    assert 'class="pick-all"' in text and 'class="selbar" hidden' in text  # (they wait for their script)
    assert 'class="read-text-picked" hidden' in text and 'class="read-model-picked" hidden' in text  # (Read text, Read with model: for the rows chosen)
    assert re.search(r'<form class="rowsearch" hidden.*?<option value="author">Author</option><option value="title">Title</option>', text, re.S)
