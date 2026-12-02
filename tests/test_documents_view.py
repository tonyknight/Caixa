"""The Documents ▸ PDF view (ticket 20261124-17): the index's link to it, and the page itself."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa.box import Box
from caixa.documents.view import VIEW, index_links


def test_a_box_without_documents_has_no_link(tmp_path: Path) -> None:
    assert index_links(Box.create(tmp_path / "Box", name="Our box")) == []


def test_a_box_with_documents_links_to_the_view(tmp_path: Path, pdf_family: Any) -> None:
    from caixa import settings
    from caixa.collectors.pdfImport import PdfCollector

    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"documents.ocr": False, "documents.enrich": False})
    source = tmp_path / "pdfs"
    source.mkdir()
    shutil.copyfile(pdf_family.root / "scan_00482.pdf", source / "scan_00482.pdf")
    PdfCollector().run(box, source, {"workers": 1}, lambda step: None)
    assert index_links(box) == [
        {"group": "Documents", "links": [{"label": "PDF", "href": VIEW, "count": 1}]}
    ]


def test_the_box_index_shows_the_link(tmp_path: Path, pdf_family: Any, fixture_family: Any) -> None:
    """Messages and documents in one box: Chattr's index carries Caixa's link."""
    from caixa import settings
    from caixa.collectors.pdfImport import PdfCollector
    from caixa.collectors.registry import discover

    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"documents.ocr": False, "documents.enrich": False})
    source = tmp_path / "pdfs"
    source.mkdir()
    shutil.copyfile(pdf_family.root / "scan_00482.pdf", source / "scan_00482.pdf")
    PdfCollector().run(box, source, {"workers": 1}, lambda step: None)
    whatsapp = discover().get("whatsapp")
    chat = fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    whatsapp.run(box, chat, {}, lambda step: None)
    index = (box.root / "index.html").read_text(encoding="utf-8")
    assert '<div class="sep">Documents</div>' in index
    assert f'<a class="out" href="{VIEW}">' in index


# --- The view page (T02) -------------------------------------------------------------------------

import html  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
from html.parser import HTMLParser  # noqa: E402
from urllib.parse import unquote  # noqa: E402

from caixa.documents.pdf import ocr  # noqa: E402

needs_ocr = pytest.mark.skipif(not ocr.tools().ready, reason="OCR tools missing here")


@pytest.fixture(scope="module")
def viewed(pdf_family: Any, tmp_path_factory: pytest.TempPathFactory) -> Iterator[Box]:
    from caixa import settings
    from caixa.collectors.pdfImport import PdfCollector
    from stand_in_documents import DocumentModel
    from stub_server import StubServer

    server = StubServer()
    server.respond = DocumentModel(pdf_family).respond
    base = tmp_path_factory.mktemp("view")
    source = base / "pdfs"
    shutil.copytree(pdf_family.root, source)
    box = Box.create(base / "Box", name="Our box")
    settings.save(box, {"summaries.provider": "endpoint", "summaries.endpoint": server.endpoint,
                        "summaries.model": "stand-in-documents"})  # fmt: skip
    PdfCollector().run(box, source, {"workers": 2}, lambda step: None)
    server.close()
    yield box


class _Hrefs(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        href = dict(attrs).get("href")
        if tag == "a" and href:
            self.hrefs.append(href)


def _view(box: Box) -> str:
    return (box.root / VIEW).read_text(encoding="utf-8")


@needs_ocr
def test_the_view_is_drawn_with_the_other_pages(viewed: Box) -> None:
    page = _view(viewed)
    assert "<title>PDF documents</title>" in page and "documents, from" in page


def _tiles(page: str) -> dict[str, dict[str, str]]:
    """{author: {attribute: value}} for each tile of the authors."""
    found = {}
    for tile in re.findall(r'<a class="tile"[^>]*>.*?</a>', page, re.S):
        name = re.search(r'<span class="name">([^<]+)</span>', tile)
        assert name
        found[html.unescape(name.group(1))] = {
            key: html.unescape(value)
            for key, value in re.findall(r'(data-[a-z]+|href)="([^"]*)"', tile)
        }
    return found


@needs_ocr
def test_authors_are_identity_tiles_with_their_years(viewed: Box) -> None:
    page = _view(viewed)
    tiles = _tiles(page)
    bank = tiles["Banco Atlântico"]
    assert (
        json.loads(bank["data-counts"])["2024"] == 3
    )  # three documents of Banco Atlântico in 2024
    assert bank["href"].startswith("2024/Banco%20Atl%C3%A2ntico/")  # the newest year's page
    assert set(json.loads(bank["data-hrefs"])) >= {"2024"}
    assert 'class="face"' in page and 'class="meta"' in page  # the same tile as the index's
    # five years at a time are for the script; every year is in its data, oldest first
    strip = re.search(r'class="strip" data-years="([^"]*)" data-window="5"', page)
    assert strip and json.loads(html.unescape(strip.group(1)))[-1] == "2024"


@needs_ocr
def test_groups_unrecognized_and_no_review(viewed: Box) -> None:
    page = _view(viewed)
    tiles = _tiles(page)
    assert tiles["Unrecognized"]["href"] == "Unrecognized/Unrecognized.html"
    assert tiles["Unrecognized"]["data-group"] == "unrecognized"
    labels = re.findall(
        r'data-group="(\w+)" aria-pressed="\w+">([A-Za-z]+) <span class="cnt">(\d+)</span>', page
    )
    assert [(key, label) for key, label, _ in labels] == [
        ("all", "All"),
        ("matched", "Matched"),
        ("unrecognized", "Unrecognized"),
        ("unassigned", "Unassigned"),
    ]
    assert int(labels[0][2]) == len(tiles)
    assert "To review" not in page and "By kind" not in page and 'class="year-block"' not in page


@needs_ocr
def test_one_heat_map_by_month_in_four_steps(viewed: Box) -> None:
    page = _view(viewed)
    assert page.count('class="heatgrid"') == 1
    cells = re.findall(
        r'<span class="c(?: l(\d))?" data-year="\d{4}" title="([A-Za-z]+ \d{4}): ([^"]+)"></span>',
        page,
    )
    assert len(cells) % 12 == 0 and cells  # a row for each month, a column for each year
    assert {level for level, *_ in cells if level} <= {"1", "2", "3", "4"}
    assert any(
        title == "November 2024" and what == "1 document" for _, title, what in cells
    ) or any(level for level, *_ in cells)
    assert ".l1 { background:#FFE600" in page and ".l4 { background:#FF8800" in page
    # every year is named under its column when even (the first year may be odd: its label waits)
    labels = re.findall(r'<span data-year="(\d{4})">(\d{4})?</span>', page)
    assert labels and all((int(y) % 2 == 0) == bool(name) for y, name in labels)


@needs_ocr
def test_the_authors_cover_every_document(viewed: Box) -> None:
    page = _view(viewed)
    total = sum(sum(json.loads(t["data-counts"]).values()) for t in _tiles(page).values())
    assert total == 15
    assert 'data-words="' in page


@needs_ocr
def test_the_tags_wait_in_a_popup(viewed: Box) -> None:
    page = _view(viewed)
    if 'class="pop tags-pop"' in page:
        # Or by default, a switch between Or and And, and no "Match" label beside them
        assert re.search(
            r'class="m-or" data-on="true">Or<.*role="switch" aria-checked="false".*class="m-and" data-on="false">And<',
            page,
            re.S,
        )
        assert "Match" not in page.split('class="pop tags-pop"', 1)[1].split("</div>", 3)[1]


@needs_ocr
def test_a_pages_find_box_finds_its_way_to_the_boxs_root(tmp_path: Path) -> None:
    """The find box is in the sidebar piece; a page in a folder says where the box's root is from it."""
    from pathlib import PurePosixPath

    from caixa.documents.sidebar import sidebar

    box = Box.create(tmp_path / "Box", name="Our box")
    piece = box.root / ".caixa" / "sidebar.html"
    piece.parent.mkdir(exist_ok=True)
    piece.write_text(
        '<nav class="sidebar"><form class="find" data-home="index.html" hidden></form>'
        '<a href="#family" data-view="family">Family</a></nav>',
        encoding="utf-8",
    )
    page = sidebar(box, PurePosixPath("Documents/PDF/2024/Banco"))
    assert (
        'data-home="../../../../index.html"' in page
        and 'href="../../../../index.html#family"' in page
    )
    assert 'data-home="index.html"' in sidebar(box, PurePosixPath("."))


def test_the_page_carries_the_boxs_sidebar_when_it_has_one(viewed: Box) -> None:
    page = _view(viewed)
    if (viewed.root / ".caixa" / "sidebar.html").is_file():
        assert 'class="sidebar"' in page and 'class="out current"' in page
    else:
        assert 'class="sidebar"' not in page


@needs_ocr
def test_every_link_is_relative_and_lands(viewed: Box) -> None:
    hrefs = _Hrefs()
    hrefs.feed(_view(viewed))
    folder = (viewed.root / VIEW).parent
    for href in hrefs.hrefs:
        assert not href.startswith(("/", "http")), href
        target = folder / unquote(href.split("#", 1)[0])
        assert target.exists(), href


@needs_ocr
def test_the_controls_wait_for_their_script(viewed: Box) -> None:
    page = _view(viewed)
    assert re.search(r'<div class="controls" hidden>', page)
    assert "/* The documents' index" in page and "/* Documents, over the page" in page


def test_the_view_script_is_in_the_policy() -> None:
    from caixa import web

    assert "documents-index.js" in [name for name, *_ in web.PAGE_SCRIPTS]
    assert len(web.page_script_hashes()) == len(web.PAGE_SCRIPTS)


def test_a_box_of_documents_alone_gets_an_index(tmp_path: Path, pdf_family: Any) -> None:
    from caixa import settings
    from caixa.collectors.pdfImport import PdfCollector

    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"documents.ocr": False, "documents.enrich": False})
    source = tmp_path / "pdfs"
    source.mkdir()
    shutil.copyfile(pdf_family.root / "scan_00482.pdf", source / "scan_00482.pdf")
    PdfCollector().run(box, source, {"workers": 1}, lambda step: None)
    index = (box.root / "index.html").read_text(encoding="utf-8")
    assert f'href="{VIEW}"' in index and "Our box" in index


# --- The PDFs on today's index (InterfaceUpdates 20261130-01) ------------------------------------


def _import_pdfs(box: Box, pdf_family: Any, folder: Path, *names: str) -> None:
    from caixa.collectors.pdfImport import PdfCollector

    folder.mkdir()
    for name in names:
        shutil.copyfile(pdf_family.root / name, folder / name)
    PdfCollector().run(box, folder, {"workers": 1}, lambda step: None)


def test_the_count_an_index_shows() -> None:
    from caixa.documents.view import shown_count

    chattr = (
        '<div class="sep">Documents</div>\n<a class="out" href="Documents/PDF/PDF.html">'
        '<span class="dot c-out"></span>PDF <span class="n">2,116</span></a>'
    )
    small = '<p><a href="Documents/PDF/PDF.html">Documents ▸ PDF</a> (3)</p>'
    assert shown_count(chattr) == 2116
    assert shown_count(small) == 3
    assert shown_count("<nav>no documents here</nav>") is None


def test_chattrs_index_is_known_past_its_styles(tmp_path: Path) -> None:
    from caixa.documents.view import chattrs_index

    box = Box.create(tmp_path / "Box", name="Our box")
    index = box.root / "index.html"
    assert not chattrs_index(box)
    styles = "<style>" + "a{}" * 10_000 + "</style>"  # Chattr's head runs to some 20 KB
    index.write_text(f'<html><head>{styles}</head><body id="top" class="index-page">', "utf-8")
    assert chattrs_index(box)
    index.write_text(f"<html><head>{styles}</head><body>Documents ▸ PDF</body>", "utf-8")
    assert not chattrs_index(box)


def test_the_small_index_follows_the_count(tmp_path: Path, pdf_family: Any) -> None:
    """A box with no messages: each PDF import brings its small index up to date."""
    from caixa import settings
    from caixa.documents.view import shown_count

    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"documents.ocr": False, "documents.enrich": False})
    _import_pdfs(box, pdf_family, tmp_path / "first", "scan_00482.pdf")
    index = box.root / "index.html"
    assert shown_count(index.read_text(encoding="utf-8")) == 1
    _import_pdfs(box, pdf_family, tmp_path / "second", "download.pdf", "Document1.pdf")
    assert shown_count(index.read_text(encoding="utf-8")) == 3


def test_a_pdf_import_redraws_todays_index(
    tmp_path: Path, pdf_family: Any, fixture_family: Any
) -> None:
    """Messages first, then PDFs, through the service as the window does: the index links the PDFs
    straight away, and an import that adds none leaves it as it was."""
    from caixa.documents.view import shown_count
    from caixa.service import Service

    chat = tmp_path / "chat"
    shutil.copytree(fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa", chat)
    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    shutil.copyfile(pdf_family.root / "scan_00482.pdf", pdfs / "scan_00482.pdf")
    service = Service(roots=[tmp_path])
    try:
        service.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
        service.call(
            "settings.set", {"values": {"documents.ocr": False, "documents.enrich": False}}
        )
        index = tmp_path / "Box" / "index.html"
        for source, collector in ((chat / "_chat.txt", "whatsapp"), (pdfs, "pdf")):
            done = service.wait(service.import_start(collector, str(source))["id"], 120)
            assert done["status"] == "done", done["error"]
        assert shown_count(index.read_text(encoding="utf-8")) == 1
        before = (index.read_bytes(), index.stat().st_mtime_ns)
        done = service.wait(service.import_start("pdf", str(pdfs))["id"], 120)
        assert done["status"] == "done", done["error"]
        assert (index.read_bytes(), index.stat().st_mtime_ns) == before
    finally:
        service.close()


def test_an_index_that_cannot_be_redrawn_costs_only_a_warning(
    tmp_path: Path, pdf_family: Any, monkeypatch: Any
) -> None:
    from caixa.service import Service

    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    shutil.copyfile(pdf_family.root / "scan_00482.pdf", pdfs / "scan_00482.pdf")
    service = Service(roots=[tmp_path])
    try:
        service.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
        service.call(
            "settings.set", {"values": {"documents.ocr": False, "documents.enrich": False}}
        )

        def broken(*args: Any) -> None:
            raise OSError("the disk is full")

        monkeypatch.setattr(Service, "_index_follows_documents", broken)
        done = service.wait(service.import_start("pdf", str(pdfs))["id"], 120)
        assert done["status"] == "done", done["error"]
        assert done["result"]["inserted"] == 1
        assert any("index was not redrawn" in w for w in done["result"]["warnings"])
    finally:
        service.close()


# --- Search in the window (ticket 20261124-18) ---------------------------------------------------


@needs_ocr
def test_the_search_form_waits_for_caixa(viewed: Box) -> None:
    page = _view(viewed)
    form = re.search(r'<form class="search" hidden[^>]*>.*?</form>', page, re.S)
    assert form, "the search form is drawn, hidden"
    assert 'aria-label="Search every page"' in form.group(0)
    types = re.findall(r'<option value="(\w+)">', form.group(0))
    assert {"statement", "bill", "invoice"} <= set(types) and "spaceship" not in types
    assert 'class="hits"' in page and "documents.search" in page
