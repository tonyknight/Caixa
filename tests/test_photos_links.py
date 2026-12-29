"""Every link of a box with photos leads somewhere, from the folder and served
(Phase1-QfotoIntegration, D13 to D16, R7)."""

from __future__ import annotations

import re
import sqlite3
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Iterator, Optional
from urllib.parse import quote, unquote, urljoin, urlsplit

import pytest
from photo_family import Family

from caixa.service import Service
from fixtures import family
from served_box import Browser, serve
from tagged_photos import tagged

pytest.importorskip("qfoto")

ANA = family.ANA.name
#: What stands after the # of these says what they show, and is no place on the page.
GALLERIES = ("Photos/index.html", "Video/index.html")


class _Links(HTMLParser):
    """What a page leads to or shows, and the places in it a link can name (the index has views)."""

    def __init__(self, page: str) -> None:
        super().__init__()
        self.found: list[str] = []
        self.places: set[str] = set()
        self.feed(page)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        for name, value in attrs:
            if name in ("href", "src", "poster") and value:
                self.found.append(value)
            elif name in ("id", "data-view") and value:
                self.places.add(value)


@pytest.fixture(scope="module")
def box(tmp_path_factory: pytest.TempPathFactory, photo_family: Family) -> Path:
    """A box with a chat with Ana, the family's photos and videos, and photos of Ana with her face."""
    from fixtures import build_all

    home = tmp_path_factory.mktemp("links")
    chat = build_all(home / "family").paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    faces = tagged(
        home / "camera",
        ("100% Ana & Rosa #1.jpg", [ANA], [f"People|Family|{ANA}"], "2023:07:04", {ANA: 0.5}),
        ("undated.jpg", [ANA], [f"People|Family|{ANA}"], ""),
    )
    service = Service(roots=[home])
    try:
        service.box_create(str(home / "Box"), name="Our box", owner=family.OWNER.name)
        for collector, source in (("whatsapp", chat), ("photos", photo_family.folder), ("photos", faces)):
            done = service.wait(service.import_start(collector, str(source), {})["id"], 300)
            assert done["status"] == "done", done["error"]
    finally:
        service.close()
    return home / "Box"


def _walk(start: str, read: Callable[[str], Optional[bytes]]) -> tuple[dict[str, _Links], list[str]]:
    """Every page that can be come to from `start`, and what is wrong: `read` gives a file of the box."""
    pages: dict[str, _Links] = {}
    wrong, waiting, seen, named = [], [start], {start}, []
    while waiting:
        at = waiting.pop()
        said = read(at)
        if said is None:
            wrong.append(at)
            continue
        if not at.endswith(".html"):
            continue
        pages[at] = _Links(said.decode("utf-8"))
        for link in pages[at].found:
            parts = urlsplit(link)
            if parts.scheme or parts.netloc:
                continue
            leads = unquote(urlsplit(urljoin("/" + quote(at), link.split("#")[0])).path)[1:]
            if parts.fragment:
                named.append((at, leads, unquote(parts.fragment)))
            if leads not in seen:
                seen.add(leads)
                waiting.append(leads)
    for at, leads, place in named:
        if leads in pages and leads not in GALLERIES and place not in pages[leads].places:
            wrong.append(f"{at}: {leads}#{place}")
    return pages, wrong


def _look(pages: dict[str, _Links], box: Path) -> None:
    assert {"index.html", "Photos/index.html", f"People/{ANA}/{ANA}.html"} <= set(pages)
    assert len([page for page in pages if page.startswith("People/")]) == 5
    with sqlite3.connect(f"file:{box}/Photos/.qfoto/data/qfoto.db?mode=ro", uri=True) as library:
        marks = {mark[:16] for (mark,) in library.execute("SELECT original_sha256 FROM cx_photo")}
    into = [link.split("#")[1] for page in pages.values() for link in page.found if "Photos/index.html#" in link]
    photos = {link[6:] for link in into if link.startswith("photo=")}
    assert len(photos) > 10 and photos <= marks
    assert all(re.match(r"photo=[0-9a-f]{16}$|q=\S+$", link) for link in into)


def test_from_the_folder(box: Path) -> None:
    pages, wrong = _walk("index.html", lambda at: (box / at).read_bytes() if (box / at).is_file() else None)
    assert wrong == []
    _look(pages, box)


@pytest.fixture(params=[False, True], ids=["changes allowed", "read-only"])
def browser(box: Path, request: pytest.FixtureRequest) -> Iterator[Browser]:
    yield from serve(box, read_only=request.param)


def test_served(box: Path, browser: Browser) -> None:
    def read(at: str) -> Optional[bytes]:
        status, _, body = browser.ask("GET", "/box/" + quote(at))
        return body if status == 200 else None

    pages, wrong = _walk("index.html", read)
    assert wrong == []
    _look(pages, box)


def test_the_gallery_leads_to_people_who_have_a_page(box: Path) -> None:
    from qfoto import commands

    linked = {one.name: one.link for one in commands.people(box / "Photos") if one.link}
    assert ANA in linked
    for link in linked.values():
        assert (box / "Photos" / unquote(link)).resolve().is_file(), link
