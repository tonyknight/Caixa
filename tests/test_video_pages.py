"""The videos on the box's own pages: the left bar, the dashboard and its years, the find box, and the way back (Istanbul/QVideo,
D36, R19)."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import pytest
from index_page import bar, cards, find_letter, piece, under
from qvideo import commands

from caixa.service import Service
from caixa.vaults import pages
from caixa.video import VIDEO
from caixa.video.find import written
from fixtures import family

MUSIC, HOME = "Music Videos", "Home Videos"


@pytest.fixture(scope="module")
def made(
    tmp_path_factory: pytest.TempPathFactory, fixture_family: Any, video_vaults: Path
) -> dict[str, Any]:
    """A box with a chat in it, before the videos came, with them, and after their import was undone."""
    at = tmp_path_factory.mktemp("pages")
    service, index = Service(roots=[at]), at / "Box" / "index.html"
    service.box_create(str(at / "Box"), name="Our box", owner=family.OWNER.name)
    chat = fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    said: dict[str, Any] = {"service": service, "box": at / "Box"}
    for name, collector, source in (
        ("before", "whatsapp", chat),
        ("after", "video", video_vaults),
    ):
        done = service.wait(service.import_start(collector, str(source), {})["id"], 300)
        others = [said for said in done["result"]["warnings"] if "Names to match" not in said]
        assert done["status"] == "done" and not others, done
        said[name] = index.read_text(encoding="utf-8")
    yield said
    service.close()


def test_the_left_bar_and_the_card(made: dict[str, Any]) -> None:
    after, box = made["after"], made["box"]
    held = {name: commands.about(box / "Video" / name) for name in (MUSIC, HOME)}
    assert "Video" not in bar(made["before"]) and 'data-section="group-video"' in bar(after)
    for name, about in held.items():
        link = f"Video/index.html#vault={name.replace(' ', '%20')}"
        assert (
            f'href="{link}"><span class="dot c-out"></span>{name} <span class="n">{about.videos}</span>'
            in bar(after)
        )
    many = sum(about.videos for about in held.values())
    link, count, line = cards(after)["Video"]
    assert (link, count) == ("Video/index.html", str(many))
    assert re.fullmatch(rf"{many} videos in 2 vaults · \d+ min · [\d.]+ [KM]B", line)
    card = after.split('<span class="k">Video</span>', 1)[1].split("</a>", 1)[0]
    assert card.count('<span class="ov-video" style="height:') == 16
    # across the years, in a colour of its own; and the years at the top begin with the oldest video
    assert re.search(r'<div class="ov-video" style="height:[\d.]+%"></div>', after)
    assert '<i class="ov-video"></i>Video' in after and ".ov-video { background:#" in after
    top = after.split('class="ov-totals"', 1)[1].split('class="ov-bars"', 1)[0]
    assert re.search(rf"\b{min(about.years[0] for about in held.values())}–\d{{4}}\b", top), top
    [source] = pages.sources_of(VIDEO, made["service"]._require_box())
    dated = sum(about.videos - about.undated for about in held.values())
    assert sum(source["months"].values()) == dated
    # the way back
    for name in held:
        page = (box / "Video" / name / ".qvideo/page/data/manifest.js").read_text(encoding="utf-8")
        assert '"back":{"name":"Our box","link":"../../index.html"}' in page


def test_what_is_in_them_is_found(made: dict[str, Any]) -> None:
    box = made["box"]

    def rows(name: str, kind: str) -> list[dict[str, Any]]:
        return [
            one for one in under(box, find_letter(name)) if one["k"] == kind and one["n"] == name
        ]

    def leads(row: dict[str, Any], vault: str, **to: str) -> None:
        page, _, rest = row["h"].partition("#")
        assert page == "Video/index.html" and row["s"].endswith(vault)
        assert {name: value for name, [value] in parse_qs(rest).items()} == {"vault": vault, **to}

    for artist in commands.artists(box / "Video" / MUSIC):
        [row] = rows(artist.name, "artist")
        leads(row, MUSIC, artist=artist.name)
    for tag in commands.tags(box / "Video" / HOME):
        [row] = rows(tag.name, "person" if tag.kind == "person" else "subject")
        leads(row, HOME, **{tag.kind or "tag": tag.name})
    days: Counter[str] = Counter()
    for name in (MUSIC, HOME):
        for video in commands.videos(box / "Video" / name):
            mark = video.fingerprint[:16]
            if video.title:
                [row] = [one for one in rows(video.title, "video") if mark in one["h"]]
                leads(row, name, video=mark)
            if name == HOME and len(video.date or "") == 10:
                days[str(video.date)] += 1
    for day, many in days.items():
        [row] = rows(written(day), "day")
        leads(row, HOME, day=day)
        assert row["a"] == [day] and row["s"].startswith(f"{many} video")
        assert row in under(box, "0")  # (by its number too: 2004-07-04)
    assert written("2004-07-04") == "4 July 2004"


def test_a_vault_that_cannot_be_read_is_led_to_all_the_same(made: dict[str, Any]) -> None:
    box = made["service"]._require_box()
    database = box.root / "Video" / HOME / ".qvideo" / "data" / "qvideo.db"
    kept = {file: file.read_bytes() for file in database.parent.glob("qvideo.db*")}
    try:
        for file in kept:
            file.unlink()
        database.write_bytes(b"no database")
        [group] = pages.links_of(VIDEO, box)
        assert [one.get("count") for one in group["links"]] == [None, 14]
        [source] = pages.sources_of(VIDEO, box)
        assert source["line"].startswith("5 artists and 14 videos · ") and source["items"] == 14
    finally:
        for file, content in kept.items():
            file.write_bytes(content)


def test_undone_nothing_is_left_of_them(made: dict[str, Any]) -> None:
    service, box = made["service"], made["box"]
    done = service.wait(service.import_undo()["id"], 300)
    assert done["status"] == "done", done["error"]
    index = (box / "index.html").read_text(encoding="utf-8")
    assert "Video" not in bar(index) and "Video" not in cards(index)
    kinds = {
        row["k"] for file in (box / ".data").glob("find-?-*.js")
        for row in piece(file)
    }  # fmt: skip
    assert not kinds & {"video", "person", "subject", "day", "artist"}
