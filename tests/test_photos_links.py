"""Every link of a box with photos leads somewhere, from the folder and served
(Phase1-QfotoIntegration, D13 to D16, R7)."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Iterator
from urllib.parse import unquote

import links
import pytest
from photo_family import Family

from caixa.service import Service
from fixtures import family
from served_box import Browser, serve
from tagged_photos import tagged

pytest.importorskip("qfoto")

ANA = family.ANA.name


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


def _look(pages: dict[str, links.Links], box: Path) -> None:
    assert {"index.html", "Photos/index.html", f"People/{ANA}/{ANA}.html"} <= set(pages)
    assert len([page for page in pages if page.startswith("People/")]) == 5
    with sqlite3.connect(f"file:{box}/Photos/.qfoto/data/qfoto.db?mode=ro", uri=True) as library:
        marks = {mark[:16] for (mark,) in library.execute("SELECT original_sha256 FROM cx_photo")}
    into = [link.split("#")[1] for page in pages.values() for link in page.found if "Photos/index.html#" in link]
    photos = {link[6:] for link in into if link.startswith("photo=")}
    assert len(photos) > 10 and photos <= marks
    assert all(re.match(r"photo=[0-9a-f]{16}$|q=\S+$", link) for link in into)


def test_from_the_folder(box: Path) -> None:
    pages, wrong = links.from_folder(box)
    assert wrong == []
    _look(pages, box)


@pytest.fixture(params=[False, True], ids=["changes allowed", "read-only"])
def browser(box: Path, request: pytest.FixtureRequest) -> Iterator[Browser]:
    yield from serve(box, read_only=request.param)


def test_served(box: Path, browser: Browser) -> None:
    pages, wrong = links.served(browser)
    assert wrong == []
    _look(pages, box)


def test_the_gallery_leads_to_people_who_have_a_page(box: Path) -> None:
    from qfoto import commands

    linked = {one.name: one.link for one in commands.people(box / "Photos") if one.link}
    assert ANA in linked
    for link in linked.values():
        assert (box / "Photos" / unquote(link)).resolve().is_file(), link
