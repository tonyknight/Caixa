"""The Photos and Videos pages (Social, ticket 20261210-11, R10, D13)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote

import pytest

from caixa.service import Service
from fixtures import family
from social_family import JOAO_ALBUM, SocialFamily

OFF = {"import_messages": False}


@pytest.fixture
def service(tmp_path: Path, fixture_family: Any) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    _import(made, "whatsapp", fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt")
    yield made
    made.close()


def _import(service: Service, collector: str, source: Path, options: dict[str, Any] | None = None) -> None:
    job = service.import_start(collector, str(source), options or {})
    done = service.wait(job["id"], 300)
    assert done["status"] == "done", done["error"]
    for queued in service.jobs_list(limit=50):
        if queued["status"] in ("queued", "running"):
            service.wait(queued["id"], 300)


def _page(tmp_path: Path, platform: str, kind: str) -> str:
    return (tmp_path / "Box" / "Social" / platform / kind / f"{kind}.html").read_text(encoding="utf-8")


def _main(page: str) -> str:
    return page.split("<main>", 1)[1].split("</main>", 1)[0]


def _links_resolve(page: str, folder: Path) -> None:
    for href in re.findall(r'(?:href|src|poster)="([^"#][^"]*)"', _main(page)):
        assert (folder / unquote(href.split("#")[0])).resolve().is_file(), href


def test_every_picture_and_each_album(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    held = social_family.expected["facebook"]
    _import(service, "facebook", social_family.facebook, OFF)
    page = _page(tmp_path, "Facebook", "Photos")
    assert "<title>Facebook photos</title>" in page and '<nav class="sidebar"' in page
    tiles = re.findall(r'<span class="attachment" data-album="(\d+)" data-day="([\d-]+)"><a href="([^"]+)"><img src="([^"]+)"', page)
    assert len(tiles) == held.pictures
    days = [t[1] for t in tiles]
    assert days == sorted(days, reverse=True)  # newest first
    chips = re.findall(r'<button type="button" class="pill" data-album="(\w+)" aria-pressed="\w+">([^<]+?) <span class="cnt">(\d+)</span>', page)
    names = {name: (key, int(n)) for key, name, n in chips}
    assert names["All"] == ("all", held.pictures)
    assert names["Summer (2017)"][1] == 1 and names["Timeline"][1] == held.timeline
    joao = names[JOAO_ALBUM.replace("'", "&#39;")]
    assert joao[1] == 3 and sum(1 for t in tiles if t[0] == joao[0]) == 3
    assert f'id="album-{joao[0]}"' in page  # (the anchor the left bar and the dashboard link to)
    assert 'class="albums-bar" hidden' in page
    _links_resolve(page, tmp_path / "Box" / "Social" / "Facebook" / "Photos")


def test_the_dashboards_album_links_reach_the_page(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "facebook", social_family.facebook, OFF)
    dashboard = (tmp_path / "Box" / "Social" / "Facebook" / "Facebook.html").read_text(encoding="utf-8")
    photos = _page(tmp_path, "Facebook", "Photos")
    for album in re.findall(r'href="Photos/Photos\.html#(album-\d+)"', dashboard):
        assert f'id="{album}"' in photos


def test_the_pictures_past_the_first_screen_are_pieces(
    service: Service, social_family: SocialFamily, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caixa.box import Box
    from caixa.social import pages

    _import(service, "facebook", social_family.facebook, OFF)
    monkeypatch.setattr(pages, "FIRST_PICTURES", 5)
    pages.draw_social(Box.open(tmp_path / "Box"))
    page = _page(tmp_path, "Facebook", "Photos")
    assert page.count('<span class="attachment"') == 5
    assert '.data/photos-1.js' in re.search(r'data-pieces="([^"]+)"', page).group(1)
    piece = (tmp_path / "Box" / "Social" / "Facebook" / "Photos" / ".data" / "photos-1.js").read_text(encoding="utf-8")
    assert piece.count('class=\\"attachment\\"') == social_family.expected["facebook"].pictures - 5


def test_the_videos_play_in_the_page(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "facebook", social_family.facebook, OFF)
    page = _page(tmp_path, "Facebook", "Videos")
    assert "<title>Facebook videos</title>" in page
    videos = re.findall(r'<video controls preload="none" src="([^"]+)"', page)
    assert len(videos) == social_family.expected["facebook"].videos
    assert all(unquote(v).endswith(".mp4") for v in videos)
    assert "Christmas Eve sparklers" in page and "· Videos ·" not in page  # its post's caption, not the export's label
    _links_resolve(page, tmp_path / "Box" / "Social" / "Facebook" / "Videos")


def test_instagrams_albums(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "instagram", social_family.instagram, OFF)
    page = _page(tmp_path, "Instagram", "Photos")
    chips = re.findall(r'class="pill" data-album="\w+" aria-pressed="\w+">([^<]+?) <span', page)
    assert chips == ["All", "Posts", "Stories", "Archived", "Profile pictures"]
    assert page.count('<span class="attachment"') == social_family.expected["instagram"].pictures
    assert len(re.findall(r"<video ", _page(tmp_path, "Instagram", "Videos"))) == 2
