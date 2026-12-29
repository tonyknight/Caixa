"""An identity's videos on their page, on their tile and in their calendar (Istanbul/QVideo, D35, R19)."""

from __future__ import annotations

import html
import re
import time
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote

import pytest

from caixa.service import Service
from fixtures import family
from home_videos import videos

commands = pytest.importorskip("qvideo.commands")

ANA = family.ANA.name
TEO = "Teo Cruz"
OWNER = family.OWNER.name
HOME = (
    f"(2023-07-04) 18-30-05 [{ANA}] [{TEO}].mp4",
    f"(2023-07-04) 19-10-00 [{ANA}] The boat.mp4",
    f"(2026-02-03) 10-00-00 [{ANA}] [{OWNER}].mp4",
    f"[{TEO}] notes.mp4",
    "(2023-07-05) 10-00-00 [Lake House].mp4",
)


def _done(service: Service, job: dict[str, Any]) -> dict[str, Any]:
    done = service.wait(job["id"], 300)
    assert done["status"] == "done", done["error"]
    assert not [
        said for said in (done["result"] or {}).get("warnings") or [] if "not redrawn" in said
    ]
    return done


@pytest.fixture
def service(tmp_path: Path, fixture_family: Any) -> Iterator[Service]:
    """A box with a chat with Ana, and home videos of her, of Teo, whom the files name, and of the owner."""
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=OWNER)
    chat = fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    _done(made, made.import_start("whatsapp", str(chat), {}))
    camera = videos(tmp_path / "camera", *HOME, people={HOME[0]: [TEO]})
    _done(
        made, made.import_start("video", str(camera), {"into": "new:home", "name": "Home Videos"})
    )
    yield made
    made.close()


@pytest.fixture
def box(service: Service, tmp_path: Path) -> Path:
    return tmp_path / "Box"


def _page(box: Path, name: str) -> Path:
    return box / "People" / name / f"{name}.html"


def _read(box: Path, name: str) -> str:
    return _page(box, name).read_text(encoding="utf-8")


def _tile(box: Path, name: str) -> str:
    index = (box / "index.html").read_text(encoding="utf-8")
    start = index.index(f'<span class="name">{html.escape(name)}</span>')
    return index[index.rindex('<a class="tile"', 0, start) : index.index("</a>", start)]


def _days(page: str) -> list[tuple[str, str]]:
    """The entries of videos: each one's day, and what it says."""
    return re.findall(
        r'data-source="video" data-date="([^"]*)".*?<a class="out" href="[^"]*">([^<]*)</a>',
        page,
        re.S,
    )


def _rows(page: str) -> list[str]:
    """The rows of pictures of videos."""
    return [
        part.split("</section>", 1)[0]
        for part in page.split('<section class="pictures"')[1:]
        if 'data-source="video"' in part
    ]


def test_their_videos_are_on_their_page(box: Path) -> None:
    page = _read(box, ANA)
    [row] = _rows(page)
    assert "<h2>Videos " in row and "See all 3 videos" in row
    # The latest first; each picture is the vault's own, leads to the video on the page that plays it, and nothing is copied.
    shown = re.findall(
        r'<a href="([^"]+)" data-date="([^"]*)" title="([^"]*)" class="video"><img src="([^"]+)"',
        row,
    )
    assert [day for _, day, _, _ in shown] == ["2026-02-03", "2023-07-04", "2023-07-04"]
    assert shown[1][2] == "The boat"
    known = {one.fingerprint[:16] for one in commands.videos(box / "Video" / "Home Videos")}
    for link, _, _, picture in shown:
        still = (_page(box, ANA).parent / unquote(picture)).resolve()
        assert still.is_file() and still.is_relative_to(
            box / "Video" / "Home Videos" / ".qvideo" / "stills"
        )
        place, _, there = link.partition("#")
        assert (_page(box, ANA).parent / place).resolve() == box / "Video" / "index.html"
        vault, mark = re.fullmatch(r"vault=([^&]*)&(?:amp;)?video=([0-9a-f]{16})", there).groups()  # type: ignore[union-attr]
        assert unquote(vault) == "Home Videos" and mark in known
    assert not [file for file in (box / "People").rglob("*") if file.suffix == ".mp4"]
    # One entry for each day, which leads to their videos of that day.
    assert _days(page) == [("2023-07-04", "2 videos"), ("2026-02-03", "1 video")]
    days = [
        unquote(html.unescape(link))
        for link in re.findall(r'<a class="out" href="([^"]*#vault=[^"]*)"', page)
    ]
    assert days[0] == f'../../Video/index.html#vault=Home Videos&q=with:"{ANA}" date:2023-07-04'
    assert "Videos they are in <b>3</b>" in page


def test_the_calendar_and_the_tile_count_them(box: Path) -> None:
    page = _read(box, ANA)
    items = re.search(r'<p class="summary">([\d,]+) items, from (\S+) to 2026-02-03\.', page)
    assert (
        items
        and f"{items.group(1)} items" in _tile(box, ANA)
        and "Video<b>3</b>" in _tile(box, ANA)
    )
    calendar = page[
        page.index('id="cal-2026"') : page.index("</details>", page.index('id="cal-2026"'))
    ]
    assert calendar.count('href="#date-2026-02-03"') == 1


def test_someone_only_in_the_videos_has_a_page(box: Path) -> None:
    assert "2 items · 2023" in _tile(box, TEO)
    page = _read(box, TEO)
    assert _days(page) == [("2023-07-04", "1 video"), ("", "1 video")]  # (one has no date)
    assert "missing%3Adate" in page
    assert _days(_read(box, OWNER)) == [
        ("2026-02-03", "1 video")
    ]  # (the owner of the box is in videos, too)
    # And the vault leads to each page. A tag nobody has said anything about has none.
    people = commands.read_people(box / "Video" / "Home Videos").people
    assert {one.name for one in people} == {ANA, TEO, OWNER}
    for one in people:
        assert one.link and (box / "Video" / "Home Videos" / unquote(one.link)).resolve() == _page(
            box, one.name
        )
    assert not _page(box, "Lake House").exists()


def test_several_vaults_and_the_photos_beside_them(
    service: Service, box: Path, tmp_path: Path
) -> None:
    pytest.importorskip("qfoto")
    from tagged_photos import tagged

    more = videos(tmp_path / "disk", f"(2023-07-04) 20-00-00 [{ANA}] Later.mp4")
    _done(
        service, service.import_start("video", str(more), {"into": "new:home", "name": "Old disk"})
    )
    _done(
        service,
        service.import_start(
            "photos", str(tagged(tmp_path / "photos", ("a.jpg", [ANA], [], "2023:07:04"))), {}
        ),
    )
    clips = videos(tmp_path / "clips", f"[{ANA}] [The Sea] [2004].mp4")
    _done(
        service,
        service.import_start(
            "video", str(clips), {"into": "new:entertainment", "name": "Music Videos"}
        ),
    )
    page = _read(box, ANA)
    assert [re.search("<h2>(.*?) <a", row).group(1) for row in _rows(page)] == ["Videos in Home Videos", "Videos in Old disk"]  # type: ignore[union-attr]
    assert sorted(_days(page)) == [
        ("2023-07-04", "1 video"),
        ("2023-07-04", "2 videos"),
        ("2026-02-03", "1 video"),
    ]
    assert (
        "Videos they are in <b>4</b>" in page
        and page.count("Videos they are in") == 1
        and "Photos they are in <b>1</b>" in page
    )
    assert 'aria-label="Photos"' in page and "Music Videos" not in page
    assert "Video<b>4</b>" in _tile(box, ANA) and "Photos<b>1</b>" in _tile(box, ANA)


def test_the_pages_follow_what_is_said_and_undone(service: Service, box: Path) -> None:
    [lake] = service.identities_names(source="video_tag")["names"]
    service.identities_new(lake["id"], kind="organization")
    _done(service, service._refresh_job("pages"))
    assert _days(_read(box, "Lake House")) == [("2023-07-05", "1 video")]
    service.identities_tag(lake["id"])
    _done(service, service._refresh_job("pages"))
    assert not _page(box, "Lake House").exists()
    _done(service, service.import_undo())
    page = _read(box, ANA)
    assert not _rows(page) and not _days(page) and "Video<b>" not in _tile(box, ANA)
    assert not _page(box, TEO).exists() and not _page(box, OWNER).exists()


def test_thousands_of_days_are_drawn_quickly(
    service: Service, box: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ana = next(
        one for one in commands.appearances(box / "Video" / "Home Videos") if one.name == ANA
    )
    days = tuple(
        commands.Day(f"{year}-{month:02}-{day:02}", 4, ana.days[0].link)
        for year in range(2005, 2020) for month in range(1, 13) for day in range(1, 29)
    )  # fmt: skip
    many = commands.Appearances(ANA, ana.names, days, ana.latest, ana.link)
    monkeypatch.setattr(commands, "appearances", lambda root, latest=12: [many])
    started = time.monotonic()
    service._index_follows_vaults(service.box, lambda step: None, people=True)
    assert time.monotonic() - started < 15  # (5,040 days, 20,160 videos)
    page = _read(box, ANA)
    assert len(_days(page)) == len(days) and "See all 20,160 videos" in page
