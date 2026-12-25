"""Identities the conversations do not show (InterfaceUpdates, ticket 20261202-03): a program using
Chattr passes them in `overview["extra_people"]`; Chattr draws their tiles and pages."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

import pytest
from fixtures import family

from chattr.database_manager import DatabaseManager
from chattr.pages import render_index, render_pages
from chattr.render import Renderer

BANK = "Banco Atlântico"
CAFE = "Café Central"

LINKS = {
    BANK: [
        {
            "group": "Documents",
            "links": [
                {
                    "label": "(2024-03) Statement",
                    "href": "Documents/PDF/2024/Banco Atlântico/a.pdf",
                    "note": "by them",
                    "date": "2024-03",
                },
                {
                    "label": "(2023-11-05) Letter",
                    "href": "Documents/PDF/2023/Banco Atlântico/b.pdf",
                    "note": "by them",
                    "date": "2023-11-05",
                },
            ],
        }
    ],
    CAFE: [
        {
            "group": "Documents",
            "links": [
                {
                    "label": "(2022) Receipt",
                    "href": "Documents/PDF/2022/Café Central/c.pdf",
                    "note": "by them",
                    "date": "2022",
                },
            ],
        }
    ],
}
OVERVIEW: dict[str, Any] = {
    "extra_people": [
        {"title": BANK},
        {"title": CAFE, "handles": [{"service": "PDF", "identifier": CAFE}]},
        {"title": family.ANA.name},  # has messages: its page is the one from them
    ],
    "identity_documents": {
        BANK: {"items": 2, "first": "2023-11-05", "last": "2024-03-01"},
        CAFE: {"items": 1, "first": "2022-01-01", "last": "2022-01-01"},
    },
}


def _tile(text: str, name: str) -> str:
    start = text.index(f'<span class="name">{html.escape(name, quote=False)}</span>')
    return text[text.rindex('<a class="tile"', 0, start) : text.index("</a>", start)]


@pytest.fixture
def drawn(full_archive, tmp_path: Path) -> tuple[Path, str]:
    with DatabaseManager(full_archive.database) as db:
        render_pages(
            Renderer(db),
            tmp_path,
            page_links=LINKS,
            overview=OVERVIEW,
            categories={BANK: "business"},
        )
    return tmp_path, (tmp_path / "index.html").read_text(encoding="utf-8")


def test_an_identity_with_only_documents_has_a_tile_and_a_page(drawn) -> None:
    out, index = drawn
    tile = _tile(index, BANK)
    assert f'data-name="{BANK}"' in tile and 'data-category="business"' in tile
    assert "2 items · 2023–2024" in tile
    assert (out / "People" / BANK / f"{BANK}.html").is_file()


def test_the_page_lists_its_documents_by_date(drawn) -> None:
    out, _ = drawn
    page = (out / "People" / BANK / f"{BANK}.html").read_text(encoding="utf-8")
    assert "(2024-03) Statement" in page and "(2023-11-05) Letter" in page
    assert page.index("y-2023") < page.index("y-2024")


def test_a_pdf_name_is_an_unrecognized_tile_with_its_handle(drawn) -> None:
    out, index = drawn
    tile = _tile(index, CAFE)
    assert 'data-category="unrecognized"' in tile and "data-name=" not in tile
    assert "&#34;service&#34;: &#34;PDF&#34;" in tile or '"service": "PDF"' in html.unescape(tile)
    assert (out / "People" / CAFE / f"{CAFE}.html").is_file()


def test_an_identity_that_has_messages_keeps_its_own_page(drawn) -> None:
    _, index = drawn
    assert len(re.findall(rf'<span class="name">{family.ANA.name}</span>', index)) == 1


def test_the_index_alone_draws_them_too(full_archive, tmp_path: Path) -> None:
    with DatabaseManager(full_archive.database) as db:
        render_index(Renderer(db), tmp_path, overview=OVERVIEW)
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert BANK in index and CAFE in index


def test_the_workers_draw_them_too(full_archive, tmp_path: Path) -> None:
    with DatabaseManager(full_archive.database) as db:
        render_pages(
            Renderer(db),
            tmp_path,
            page_links=LINKS,
            overview=OVERVIEW,
            workers=2,
            database=full_archive.database,
            parallel_from=1,
        )
    assert (tmp_path / "People" / BANK / f"{BANK}.html").is_file()
    assert (tmp_path / "People" / CAFE / f"{CAFE}.html").is_file()


def test_a_page_with_no_documents_and_no_messages_is_not_drawn(
    full_archive, tmp_path: Path
) -> None:
    with DatabaseManager(full_archive.database) as db:
        render_pages(Renderer(db), tmp_path, overview={"extra_people": [{"title": "Nobody"}]})
    assert not (tmp_path / "People" / "Nobody").exists()
    assert '<span class="name">Nobody</span>' not in (tmp_path / "index.html").read_text(
        encoding="utf-8"
    )


# --- Documents are counted wherever the identity is (T02) -------------------------------------------


ANA_LINKS = {family.ANA.name: [{"group": "Documents", "links": [
    {"label": "(2023-05) Letter", "href": "Documents/PDF/2023/Ana/a.pdf", "note": "by them",
     "date": "2023-05"},
    {"label": "(2019-01-02) Card", "href": "Documents/PDF/2019/Ana/b.pdf", "note": "names them",
     "date": "2019-01-02"},
]}]}
ANA_DOCUMENTS = {family.ANA.name: {"items": 2, "first": "2019-01-02", "last": "2023-05-01"}}


def _count(text: str) -> int:
    return int(re.search(r'<span class="meta">([\d,]+) items?', text).group(1).replace(",", ""))


def test_documents_are_counted_in_the_tile_of_an_identity_with_messages(
    full_archive, tmp_path: Path
) -> None:
    with DatabaseManager(full_archive.database) as db:
        render_pages(Renderer(db), tmp_path / "a")
        render_pages(
            Renderer(db), tmp_path / "b", page_links=ANA_LINKS,
            overview={"identity_documents": ANA_DOCUMENTS},
        )
    plain = _tile((tmp_path / "a" / "index.html").read_text(encoding="utf-8"), family.ANA.name)
    with_documents = _tile((tmp_path / "b" / "index.html").read_text(encoding="utf-8"), family.ANA.name)
    assert _count(with_documents) == _count(plain) + 2
    assert "<i class=\"s-pdf\"></i>PDF<b>2</b>" in with_documents
    first_year = re.search(r'<span class="when">(\d{4})', with_documents).group(1)
    assert first_year <= "2019"  # the span reaches back to the oldest document


def test_a_tile_says_what_its_page_says(full_archive, tmp_path: Path) -> None:
    with DatabaseManager(full_archive.database) as db:
        render_pages(
            Renderer(db), tmp_path, page_links={**LINKS, **ANA_LINKS},
            overview={**OVERVIEW, "identity_documents": {**OVERVIEW["identity_documents"], **ANA_DOCUMENTS}},
        )
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    for name in (BANK, CAFE, family.ANA.name):
        page = (tmp_path / "People" / name / f"{name}.html").read_text(encoding="utf-8")
        found = re.search(r'<p class="summary">([\d,]+) items?, from', page)
        assert found, name
        total = int(found.group(1).replace(",", ""))
        assert total == _count(_tile(index, name)), name


# --- The numbers agree, and the index stays small (T05) ------------------------------------------


def test_thousands_of_them_keep_the_index_small_and_the_numbers_agreeing(
    full_archive, tmp_path: Path
) -> None:
    known = [{"title": f"Identity {n:04d}"} for n in range(3000)]
    unmatched = [
        {"title": f"Name {n:04d}", "handles": [{"service": "PDF", "identifier": f"Name {n:04d}"}]}
        for n in range(1000)
    ]
    said = {p["title"]: {"items": 1 + n % 4, "first": "2020-05-01", "last": "2023-02-01"}
            for n, p in enumerate([*known, *unmatched])}  # fmt: skip
    categories = {p["title"]: ("family", "business", "friends", "")[n % 4] for n, p in enumerate(known)}
    with DatabaseManager(full_archive.database) as db:
        render_index(
            Renderer(db), tmp_path, categories=categories,
            overview={"extra_people": [*known, *unmatched], "identity_documents": said},
        )
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert len(index.encode()) < 300 * 1024  # the rest is in pieces beside it
    assert len(list((tmp_path / ".data").glob("identities-*.js"))) >= 1
    counts = dict(re.findall(r'data-view="(all|unassigned|unrecognized|business)"[^>]*>.*?<span class="n">([\d,]+)</span>', index, re.S))
    # what the sidebar counts is what the tiles are, whichever list they are in
    pieces = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / ".data").glob("identities-*.js"))
    tiles = index + pieces
    tile = r'<a class=\\?"tile\\?"[^>]*?data-category=\\?"{}\\?"'
    for view in ("unrecognized", "business"):
        shown = int(counts[view].replace(",", ""))
        assert shown == len(re.findall(tile.format(view), tiles)), view
    # the "people" on All's strip (and the Dashboard) is the All count: nobody is left out of it,
    # and a name nobody matched is not in it
    strip = re.search(r'<div class="card-stat"><b>([\d,]+)</b><span>people</span>', index)
    assert strip and strip.group(1) == counts["all"]


# --- Pictures the program using Chattr has of them (Phase1-QfotoIntegration, ticket 09) ----------


def _photos(folder: str = "Photos") -> dict[str, Any]:
    """Three photos and a video of someone, over two days, as Caixa tells of them."""
    return {
        "group": "Photos",
        "source": "Photos",
        "linked": "Photos they are in",
        "all": {"label": "See all 4", "href": f"{folder}/index.html#q=person:%22Ana+Maria%22"},
        "pictures": [
            {"src": f"{folder}/.qfoto/thumbs/small/b c.jpg", "href": f"{folder}/index.html#photo=00ff",
             "label": "At the <bridge>", "date": "2031-02-03", "video": True},
            {"src": f"{folder}/.qfoto/thumbs/small/a.jpg", "href": f"{folder}/index.html#photo=11ff",
             "label": "", "date": "2031-02-03"},
            {"src": "../elsewhere.jpg", "href": f"{folder}/index.html#photo=22ff", "date": "2031"},
        ],
        "links": [
            {"label": "2 photos and 1 video", "items": 3, "date": "2031-02-03",
             "href": f"{folder}/index.html#q=person:%22Ana+Maria%22+date:2031-02-03"},
            {"label": "1 photo", "items": 1, "date": "",
             "href": f"{folder}/index.html#q=person:%22Ana+Maria%22+missing:date"},
        ],
    }  # fmt: skip


def _with_photos(full_archive, out: Path, name: str) -> tuple[str, str]:
    said = {"items": 6, "first": "2023-11-05", "last": "2031-02-03", "sources": {"PDF": 2, "Photos": 4}}
    with DatabaseManager(full_archive.database) as db:
        render_pages(
            Renderer(db), out, page_links={name: [*LINKS[BANK], _photos()]},
            overview={"extra_people": [{"title": BANK}], "identity_documents": {name: said}},
        )  # fmt: skip
    return (
        (out / "People" / name / f"{name}.html").read_text(encoding="utf-8"),
        (out / "index.html").read_text(encoding="utf-8"),
    )


@pytest.mark.parametrize("name", [BANK, family.ANA.name])
def test_pictures_are_on_the_page_and_lead_to_where_they_are(
    full_archive, tmp_path: Path, name: str
) -> None:
    page, _ = _with_photos(full_archive, tmp_path, name)
    section = page[page.index('<section class="pictures"') :]
    section = section[: section.index("</section>")]
    # Each by its small picture, where it lies: nothing is copied. One that is outside is left out.
    assert re.findall(r'src="([^"]+)"', section) == [
        "../../Photos/.qfoto/thumbs/small/b%20c.jpg",
        "../../Photos/.qfoto/thumbs/small/a.jpg",
    ]
    assert re.findall(r'href="([^"]+)"', section) == [
        "../../Photos/index.html#q=person:%22Ana+Maria%22",
        "../../Photos/index.html#photo=00ff",
        "../../Photos/index.html#photo=11ff",
    ]
    assert "See all 4" in section and "At the &lt;bridge&gt;" in section
    # The day is one entry, whatever it holds; the photos are not listed once more above.
    assert page.count("2 photos and 1 video") == 1
    day = page[page.index("2 photos and 1 video") - 400 : page.index("2 photos and 1 video")]
    assert 'data-items="3"' in day and 'data-date="2031-02-03"' in day
    assert 'href="../../Photos/index.html#q=person:%22Ana+Maria%22+date:2031-02-03"' in day


@pytest.mark.parametrize("name", [BANK, family.ANA.name])
def test_the_counts_and_dates_have_them(full_archive, tmp_path: Path, name: str) -> None:
    page, index = _with_photos(full_archive, tmp_path, name)
    tile = _tile(index, name)
    assert '<i class="s-pdf"></i>PDF<b>2</b>' in tile and '<i class="s-photos"></i>Photos<b>4</b>' in tile
    assert 'data-documents="2"' in tile  # (what can be ungrouped: documents, not photos)
    found = re.search(r'<p class="summary">([\d,]+) items, from (\S+) to (\S+)\.</p>', page)
    assert found and int(found.group(1)) == _count(tile)
    assert found.group(3) == "2031-02-03" and "to 2031-02-03" in tile
    assert "Photos they are in <b>4</b>" in page and "Documents by or naming them <b>2</b>" in page


def test_a_page_without_pictures_has_no_section_for_them(drawn) -> None:
    out, _ = drawn
    page = (out / "People" / BANK / f"{BANK}.html").read_text(encoding="utf-8")
    assert '<section class="pictures"' not in page


def test_an_archive_without_messages_is_drawn_when_asked(chattr_root: Path, tmp_path: Path) -> None:
    from chattr import commands
    from chattr.config import Settings

    def drawn(**more: Any) -> Any:
        return commands.publish(
            Settings.load(chattr_root), out=tmp_path / "out", pages_list=tmp_path / "pages.json",
            page_links=LINKS, overview=OVERVIEW, **more,
        )  # fmt: skip

    assert drawn() is None and not (tmp_path / "out").exists()
    assert drawn(even_empty=True)
    index = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    assert 'class="index-page"' in index and "2 items · 2023–2024" in _tile(index, BANK)
    assert (tmp_path / "out" / "People" / CAFE / f"{CAFE}.html").is_file()


# --- A face in place of the initials (Phase1-QfotoIntegration, ticket 11) -------------------------


def test_a_face_that_is_given_stands_over_the_initials(full_archive, tmp_path: Path) -> None:
    faces = {
        BANK: "Photos/faces/Banco Atlântico/a #1.jpg",
        family.ANA.name: "Photos/faces/ana.jpg",
        CAFE: "../elsewhere.jpg",  # (outside: left out)
    }
    with DatabaseManager(full_archive.database) as db:
        render_pages(Renderer(db), tmp_path, page_links=LINKS, overview={**OVERVIEW, "faces": faces})
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    shown = re.search(r'<span class="face [^"]*" aria-hidden="true">(.*?)</span>', _tile(index, BANK))
    assert shown and shown.group(1) == (
        'BA<img src="Photos/faces/Banco%20Atl%C3%A2ntico/a%20%231.jpg" alt="" loading="lazy" decoding="async" draggable="false">'
    )
    assert 'src="Photos/faces/ana.jpg"' in _tile(index, family.ANA.name)
    assert "<img" not in _tile(index, CAFE)
    page = (tmp_path / "People" / BANK / f"{BANK}.html").read_text(encoding="utf-8")
    assert re.search(r'<span class="bar-face [^>]*>BA<img src="../../Photos/faces/Banco%20Atl%C3%A2ntico/a%20%231.jpg"', page)


def test_another_face_draws_that_page_again_and_no_other(full_archive, tmp_path: Path) -> None:
    def drawn(faces: dict[str, str]) -> dict[str, Any]:
        said: dict[str, Any] = {}
        with DatabaseManager(full_archive.database) as db:
            render_pages(
                Renderer(db), tmp_path / "out", page_links=LINKS, overview={**OVERVIEW, "faces": faces},
                pages_list=tmp_path / "pages.json", stats=said,
            )  # fmt: skip
        return said

    drawn({BANK: "Photos/a.jpg"})
    assert drawn({BANK: "Photos/a.jpg"})["written"] == 0
    assert drawn({BANK: "Photos/b.jpg"})["written"] == 1
