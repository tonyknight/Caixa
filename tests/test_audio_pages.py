"""The audio on the box's own pages: the left bar, the dashboard, and the way back from the player
(Phase1-QaudioIntegration, D15, D16, D18, R9)."""

from __future__ import annotations

import html
import json
import re
import shutil
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator

import pytest
from qaudio import commands

from caixa import audio
from caixa.audio import pages
from caixa.service import Service
from fixtures import family


def take(service: Service, collector: str, source: Path, **options: Any) -> None:
    done = service.wait(service.import_start(collector, str(source), options)["id"], 300)
    assert done["status"] == "done", done["error"]
    assert not [w for w in done["result"]["warnings"] if "not redrawn" in w]


@pytest.fixture
def service(tmp_path: Path, fixture_family: Any) -> Iterator[Service]:
    """A box with a chat in it."""
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    take(
        made,
        "whatsapp",
        fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt",
    )
    yield made
    made.close()


def bar(page: str) -> str:
    return page.split('<nav class="sidebar"', 1)[1].split("</nav>", 1)[0]


def cards(page: str) -> dict[str, tuple[str, str, str]]:
    """The dashboard's cards that lead somewhere: a name, and its address, its number and its line."""
    found = re.findall(
        r'<a class="ov-box ov-source" href="([^"]*)"><span class="k">([^<]*)</span><b>([^<]*)</b>'
        r'<span class="line">([^<]*)</span>',
        page,
    )
    return {
        html.unescape(name): (link, count, html.unescape(line)) for link, name, count, line in found
    }


def back(vault: Path) -> Any:
    """Where the player says that it came from."""
    text = (vault / ".qaudio" / "page" / "data" / "manifest.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("{") : text.rindex("}") + 1])["back"]


def test_the_vaults_come_and_go_with_their_import(
    service: Service, audio_vaults: Path, tmp_path: Path
) -> None:
    box, index = tmp_path / "Box", tmp_path / "Box" / "index.html"
    before = index.read_text(encoding="utf-8")
    assert audio.FOLDER not in bar(before)
    take(service, "audio", audio_vaults)
    after = index.read_text(encoding="utf-8")
    songs, radio = (commands.about(box / "Audio" / name) for name in ("Songs", "Old Time Radio"))
    drawn = re.compile(r'<div class="ov-bars".*?<div class="ov-axis', re.S)
    audio_part = re.compile(r'<div class="ov-audio" style="height:[\d.]+%"></div>')
    for name, held in (("Old Time Radio", radio), ("Songs", songs)):
        link = f"Audio/index.html#vault={name.replace(' ', '%20')}"
        assert (
            f'href="{link}"><span class="dot c-out"></span>{name} <span class="n">{held.recordings}</span>'
            in bar(after)
        )
    # Its group is a section of its own in the left bar; the dashboard has one card for all of it, with its years.
    assert 'data-section="group-audio"' in bar(after)
    assert not cards(after).keys() & {"Songs", "Old Time Radio"}
    link, count, line = cards(after)["Audio"]
    assert (link, count) == ("Audio/index.html", str(songs.recordings + radio.recordings))
    assert re.fullmatch(
        rf"{radio.recordings} episodes and {songs.recordings} songs in 2 vaults · \d+ min · [\d.]+ [KM]B", line
    )
    card = after.split('<span class="k">Audio</span>', 1)[1].split("</a>", 1)[0]
    assert card.count('<span class="ov-audio" style="height:') == 16
    # The years at the top begin with its oldest song.
    top = after.split('class="ov-totals"', 1)[1].split('class="ov-bars"', 1)[0]
    assert re.search(rf"\b{min(songs.years[0], radio.years[0])}–\d{{4}}\b", top), top  # type: ignore[index]
    # And it is in the timeline, in its own colour, beside the messages.
    assert audio_part.search(drawn.findall(after)[0]) and not audio_part.search(before)
    assert '<i class="ov-audio"></i>Audio' in after and '<i class="ov-messages"></i>Messages' in after
    assert re.search(r"\.ov-audio \{ background:#[0-9a-f]{6}; \}", after)
    # No identity came of it.
    assert re.findall(r'<a class="tile"[^>]* data-name="([^"]*)"', after) == re.findall(
        r'<a class="tile"[^>]* data-name="([^"]*)"', before
    )
    # The player leads back to the box, and that is not taken for something a person did.
    for name in ("Songs", "Old Time Radio"):
        said = back(box / "Audio" / name)
        assert said == {"name": "Our box", "link": "../../index.html"}
        assert (box / "Audio" / name / said["link"]).resolve() == index
    assert service.import_undo_info()["since"] == []
    done = service.wait(service.import_undo()["id"], 300)
    assert done["status"] == "done", done["error"]
    assert audio.FOLDER not in bar(index.read_text(encoding="utf-8"))
    assert "Audio" not in cards(index.read_text(encoding="utf-8"))


def test_what_cannot_be_read_is_led_to_all_the_same(
    service: Service, audio_vaults: Path, tmp_path: Path
) -> None:
    take(service, "audio", audio_vaults / "Songs")
    box = service._require_box()
    database = tmp_path / "Box" / "Audio" / "Songs" / ".qaudio" / "data" / "qaudio.db"
    for file in database.parent.glob("qaudio.db*"):
        file.unlink()
    database.write_bytes(b"no database")
    assert pages.links(box) == [
        {"group": "Audio", "links": [{"label": "Songs", "href": "Audio/index.html#vault=Songs"}]}
    ]
    assert pages.sources(box) == []
    shutil.rmtree(tmp_path / "Box" / "Audio")
    assert pages.links(box) == [] == pages.sources(box)


def test_one_vault_says_what_is_in_it(
    service: Service, audio_vaults: Path, tmp_path: Path
) -> None:
    take(service, "audio", audio_vaults / "Songs")
    songs = commands.about(tmp_path / "Box" / "Audio" / "Songs")
    link, count, line = cards((tmp_path / "Box" / "index.html").read_text(encoding="utf-8"))["Audio"]
    assert (link, count) == ("Audio/index.html#vault=Songs", str(songs.recordings))
    assert line.startswith(
        f"{songs.names} artists, {songs.albums} albums and {songs.recordings} songs · "
    )
    [source] = pages.sources(service._require_box())
    assert (source["name"], source["slug"], source["items"]) == ("Audio", "audio", songs.recordings)
    # Where only the year is known, the year's first month has it, as with documents and photos.
    assert all(re.fullmatch(r"\d{4}-\d\d", month) for month in source["months"])
    assert sum(source["months"].values()) == sum(songs.months.values())
    assert (source["first"][:4], source["last"][:4]) == tuple(str(year) for year in songs.years or ())
    assert re.fullmatch(r"\d{4}-\d\d-\d\d", source["first"])


def test_how_long_and_how_much() -> None:
    assert [pages.long(s) for s in (0, 59, 180, 3600 * 4 + 27 * 60, 86400, 86400 * 12 + 4 * 3600)] == [
        "1 min", "1 min", "3 min", "4 h 27 min", "1 day", "12 days 4 h",
    ]  # fmt: skip
    assert [pages.size(n) for n in (12, 2048, 5 * 1024**3, 3 * 1024**4)] == [
        "12 bytes",
        "2.0 KB",
        "5.0 GB",
        "3.0 TB",
    ]
    assert pages.address("A & B #1") == "Audio/index.html#vault=A%20%26%20B%20%231"


@pytest.mark.parametrize("ask", ["about", "everyone", "recordings"])
def test_trouble_with_the_audio_does_not_hold_back_the_pages(
    service: Service, audio_vaults: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ask: str
) -> None:
    take(service, "audio", audio_vaults)

    def trouble(*_: Any, **__: Any) -> Any:
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(commands, ask, trouble)
    changed = service.people_categorize(["Ana Costa"], "family")
    done = service.wait(changed["job"]["id"], 60)
    assert done["status"] == "done", done["error"]
    page = (tmp_path / "Box" / "index.html").read_text(encoding="utf-8")
    assert 'data-category="family"' in page and "Old Time Radio" in bar(page)


def test_with_a_qaudio_older_than_caixa_there_is_a_card_without_a_graph(
    service: Service, audio_vaults: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = commands.about

    def about(vault: Path) -> Any:  # as it was before it told of the months
        return SimpleNamespace(**{k: v for k, v in vars(now(vault)).items() if k != "months"})

    monkeypatch.setattr(commands, "about", about)
    take(service, "audio", audio_vaults)
    assert "Audio" in cards((tmp_path / "Box" / "index.html").read_text(encoding="utf-8"))
