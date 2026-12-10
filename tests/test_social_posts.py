"""The Posts page (Social, ticket 20261210-10, R9, D12, D14)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote

import pytest

from caixa.service import Service
from fixtures import family
from social_family import SocialFamily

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


def _posts(tmp_path: Path, platform: str = "Facebook") -> str:
    return (tmp_path / "Box" / "Social" / platform / "Posts" / "Posts.html").read_text(encoding="utf-8")


def _cards(page: str) -> list[str]:
    return re.findall(r'<article class="post".*?</article>', page, re.S)


def test_every_post_newest_first(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    held = social_family.expected["facebook"]
    _import(service, "facebook", social_family.facebook, OFF)
    page = _posts(tmp_path)
    assert "<title>Facebook posts</title>" in page and '<nav class="sidebar"' in page
    cards = _cards(page)
    assert len(cards) == held.posts
    years = [int(re.search(r'data-year="(\d{4})"', c).group(1)) for c in cards]
    assert years == sorted(years, reverse=True) and years[0] == 2022 and years[-1] == 2016
    assert all(re.search(r'<article class="post" id="post-[\w-]+"', c) for c in cards)


def test_a_card_says_everything_the_post_holds(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "facebook", social_family.facebook, OFF)
    cards = _cards(_posts(tmp_path))
    party = next(c for c in cards if "Parabéns, João! 40 anos" in c)
    assert re.search(r'<time datetime="2018-03-1[23]T\d\d:05:00[+-]\d\d:\d\d">', party)  # (in the computer's zone)
    pictures = re.findall(r'<span class="attachment"><a href="([^"]+)"><img src="([^"]+)"', party)
    assert len(pictures) == 3
    for href, thumb in pictures:
        assert re.fullmatch(r"\.\./Photos/João's 40th Aniversário/\(2018-03-1[23]\) \d\d-05-00(?: [23])?\.jpg", unquote(href))
        assert thumb.startswith("../../../.data/social/facebook/")
    assert "Beatriz Lima" in party and 'class="album-link"' in party
    july = next(c for c in cards if "Fourth of July" in c)
    assert re.search(r'<a href="\.\./\.\./\.\./People/Ana%20Costa/Ana%20Costa\.html">Ana Costa</a>', july)
    cafe = next(c for c in cards if "Pastéis de nata" in c)
    assert 'class="place">Café Lisboa<' in cafe
    assert "also on Instagram" in next(c for c in cards if "O Douro" in c)
    assert 'class="kind">Memory<' in next(c for c in cards if "Four years ago" in c)
    sparklers = next(c for c in cards if "sparklers" in c)
    assert re.search(r'<a class="video" href="\.\./Videos/\(2021-12-2[45]\)(?: |%20)\d\d-00-00\.mp4"', sparklers)


def test_the_heat_map_and_the_years(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "facebook", social_family.facebook, OFF)
    page = _posts(tmp_path)
    heat = page.split('aria-label="Posts by month"', 1)[1].split("</section>", 1)[0]
    assert len(re.findall(r'<span class="c[ "]', heat)) == 12 * 7  # every month of 2016 to 2022
    assert 'data-year="2016"' in heat and 'data-year="2017"' in heat  # (every year of the span)
    years = page.split('class="years-bar"', 1)[1].split("</div>", 1)[0]
    offered = re.findall(r'data-year="(\d{4}|all)"', years)
    assert offered == ["all", "2022", "2021", "2020", "2019", "2018", "2016"]  # 2017 had none
    assert 'class="years-bar" hidden' in page  # (shown by the script; without it, every post is there)


def test_every_link_reaches_a_file(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "facebook", social_family.facebook, OFF)
    folder = tmp_path / "Box" / "Social" / "Facebook" / "Posts"
    page = _posts(tmp_path).split("<main>", 1)[1].split("</main>", 1)[0]  # (the left bar: ticket 14, all pages drawn)
    for href in re.findall(r'(?:href|src)="([^"#][^"]*)"', page):
        if href.startswith(("http:", "https:", "mailto:")):
            continue
        if href.split("#")[0].endswith("Photos/Photos.html"):  # (drawn by ticket 20261210-11, which checks it)
            continue
        assert (folder / unquote(href.split("#")[0])).resolve().is_file(), href


def test_the_posts_past_the_first_screen_are_pieces(
    service: Service, social_family: SocialFamily, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caixa.box import Box
    from caixa.social import pages

    _import(service, "facebook", social_family.facebook, OFF)
    monkeypatch.setattr(pages, "FIRST_SCREEN", 3)
    pages.draw_social(Box.open(tmp_path / "Box"))
    page = _posts(tmp_path)
    assert len(_cards(page)) == 3
    listed = re.search(r'data-pieces="([^"]+)"', page).group(1)
    assert ".data/posts-1.js" in listed
    piece = (tmp_path / "Box" / "Social" / "Facebook" / "Posts" / ".data" / "posts-1.js").read_text(encoding="utf-8")
    assert piece.startswith('Caixa.piece({"key":"posts"') and piece.count("post-") >= 4
    assert "lightbox" in page and "Social pages: the box" in page  # its scripts


def test_instagram_posts(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "instagram", social_family.instagram, OFF)
    cards = _cards(_posts(tmp_path, "Instagram"))
    assert len(cards) == social_family.expected["instagram"].posts  # (stories and archived posts are in Photos)
    douro = next(c for c in cards if "O Douro" in c)
    assert douro.count('<span class="attachment">') == 2 and "also on Facebook" in douro
