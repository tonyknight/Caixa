"""Every link of a box with videos leads somewhere, from the folder and served (Istanbul/QVideo, R19)."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Iterator
from urllib.parse import parse_qsl, unquote

import links
import pytest
from home_videos import videos
from photo_family import Family

from caixa.service import Service
from fixtures import family
from served_box import Browser, serve
from tagged_photos import tagged

commands = pytest.importorskip("qvideo.commands")
pytest.importorskip("qfoto")
pytest.importorskip("qaudio")

ANA = family.ANA.name
ODD = "100% Rosa & Zé #1"


@pytest.fixture(scope="module")
def box(
    tmp_path_factory: pytest.TempPathFactory, photo_family: Family, audio_vaults: Path, video_vaults: Path
) -> Path:  # fmt: skip
    """A box with a chat with Ana; her photos and home videos, which came as one folder; and vaults of songs, of music videos
    and of home videos."""
    from fixtures import build_all

    home = tmp_path_factory.mktemp("links")
    chat = build_all(home / "family").paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    camera = tagged(
        home / "camera", ("ana.jpg", [ANA, ODD], [f"People|Family|{ANA}"], "2023:07:04", {ANA: 0.5})
    )
    named = [f"(2023-07-04) 18-30-0{n} [{ANA}] [{ODD}].mp4" for n in range(3)]
    videos(camera, *named, "(2023-07-05) [Lake House] 50% #2.mp4", people={named[0]: [ODD]})
    service = Service(roots=[tmp_path_factory.getbasetemp()])
    try:
        service.box_create(str(home / "Box"), name="Our box", owner=family.OWNER.name)
        for collector, source in (("whatsapp", chat), ("audio", audio_vaults / "Songs"), ("video", video_vaults),
                                  ("photos", photo_family.folder), ("photos", camera)):  # fmt: skip
            done = service.wait(service.import_start(collector, str(source), {})["id"], 300)
            assert done["status"] == "done", done["error"]
    finally:
        service.close()
    return home / "Box"


def _look(pages: dict[str, links.Links], box: Path) -> None:
    assert {"index.html", "Photos/index.html", "Video/index.html", "Audio/index.html"} <= set(pages)
    assert {f"People/{ANA}/{ANA}.html", f"People/{ODD}/{ODD}.html"} <= set(pages)
    held = {
        one.name: {video.fingerprint[:16] for video in commands.videos(one)}
        for one in commands.vaults(box / "Video")
    }
    assert set(held) == {"Music Videos", "Home Videos"}
    into = {
        html.unescape(link).split("#")[1]
        for page in pages.values()
        for link in page.found
        if "Video/index.html#" in link
    }
    said = [dict(parse_qsl(link, strict_parsing=True)) for link in into]
    assert {one["vault"] for one in said} == set(held)
    shown = [one for one in said if "video" in one]
    assert len(shown) >= 3 and all(one["video"] in held[one["vault"]] for one in shown)
    kinds = {"vault", "view", "video", "person", "tag", "artist", "q", "day", "year"}
    assert {key for one in said for key in one} <= kinds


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


def test_the_videos_lead_to_people_who_have_a_page(box: Path) -> None:
    vault = box / "Video" / "Home Videos"
    linked = {one.name: one.link for one in commands.read_people(vault).people if one.link}
    assert {ANA, ODD} <= set(linked)
    for link in linked.values():
        assert (vault / unquote(link)).resolve().is_file(), link


def test_the_find_box_leads_to_what_is_there(box: Path) -> None:
    said = "".join(file.read_text(encoding="utf-8") for file in (box / ".data").glob("find-*"))
    names = {one.name for one in commands.vaults(box / "Video")}
    found = re.findall(r'"(Video/index\.html#[^"]+)"', said)
    assert len(found) > 20
    for link in found:
        keys = dict(parse_qsl(link.split("#")[1], strict_parsing=True))
        assert keys["vault"] in names
        if "video" in keys:
            mark = keys["video"]
            assert (box / "Video" / keys["vault"] / ".qvideo" / "stills" / f"{mark}-s.jpg").is_file(), link  # fmt: skip
