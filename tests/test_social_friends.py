"""The Friends and Followers pages (Social, ticket 20261210-12, R11, D16)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote

import pytest

from caixa.service import Service
from fixtures import family
from social_family import BEATRIZ, CARLOS, SocialFamily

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


def _tiles(page: str) -> dict[str, str]:
    found = re.findall(r'(<div class="tile friend".*?</div>\s*</div>)', page, re.S)
    return {re.search(r'<span class="name">([^<]+)</span>', t).group(1): t for t in found}


def test_each_friend_as_a_tile(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    held = social_family.expected["facebook"]
    _import(service, "facebook", social_family.facebook, OFF)
    page = (tmp_path / "Box" / "Social" / "Facebook" / "Friends.html").read_text(encoding="utf-8")
    assert "<title>Facebook friends</title>" in page and '<nav class="sidebar"' in page
    tiles = _tiles(page)
    assert set(tiles) == set(held.friends) | set(held.removed_friends)
    ana = tiles["Ana Costa"]
    assert 'data-status="matched"' in ana and re.search(r'data-found="\d+"', ana)
    link = re.search(r'<a class="identity" href="([^"]+)">Ana Costa</a>', ana).group(1)
    assert (tmp_path / "Box" / "Social" / "Facebook" / unquote(link)).resolve().is_file()
    assert 'data-status="pending"' in tiles[BEATRIZ] and "Waiting to be matched" in tiles[BEATRIZ]
    assert "Removed friend" in tiles[CARLOS] and 'data-relation="removed_friend"' in tiles[CARLOS]
    assert re.search(r"Friend since \d{4}", tiles[BEATRIZ])
    assert 'class="face h' in ana and ">AC<" in ana  # the identities' look
    assert 'class="people-filters" hidden' in page
    filters = re.findall(r'data-filter="(\w+)"', page)
    assert filters == ["all", "matched", "pending"]
    assert "<input" not in page.split("<main>", 1)[1]  # (the tools come with the script, served)


def test_followers_once_each(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    held = social_family.expected["instagram"]
    _import(service, "instagram", social_family.instagram, OFF)
    page = (tmp_path / "Box" / "Social" / "Instagram" / "Followers.html").read_text(encoding="utf-8")
    tiles = _tiles(page)
    assert set(tiles) == set(held.followers) | set(held.following)
    assert "Follower · Following" in tiles["rui.pereira.example"]
    assert 'data-relation="follower following"' in tiles["rui.pereira.example"]
    assert "Following" in tiles["lisbon.bakery.example"] and "Follower" not in tiles["lisbon.bakery.example"]
    assert re.findall(r'data-filter="(\w+)"', page) == ["all", "matched", "pending", "follower", "following"]


def test_many_friends_are_pieces(
    service: Service, social_family: SocialFamily, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caixa.box import Box
    from caixa.social import pages

    _import(service, "facebook", social_family.facebook, OFF)
    monkeypatch.setattr(pages, "FIRST_PEOPLE", 2)
    pages.draw_social(Box.open(tmp_path / "Box"))
    page = (tmp_path / "Box" / "Social" / "Facebook" / "Friends.html").read_text(encoding="utf-8")
    assert len(_tiles(page)) == 2 and ".data/friends-1.js" in page
    assert (tmp_path / "Box" / "Social" / "Facebook" / ".data" / "friends-1.js").is_file()
