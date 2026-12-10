"""The dashboards (Social, ticket 20261210-09, R8, D15): a card for each platform on the box's
Dashboard, and each platform's own dashboard page."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterator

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


def test_the_platforms_are_sources_of_the_box(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    from caixa.box import Box
    from caixa.dashboard import overview

    held = social_family.expected["facebook"]
    _import(service, "facebook", social_family.facebook, OFF)
    sources = overview(Box.open(tmp_path / "Box"))["sources"]
    assert [s["slug"] for s in sources] == ["facebook"]
    facebook = sources[0]
    assert facebook["name"] == "Facebook" and facebook["href"] == "Social/Facebook/Facebook.html"
    assert facebook["items"] == held.posts + held.pictures + held.videos
    assert facebook["line"] == f"{held.posts} posts · {held.pictures} pictures · {held.videos} videos"
    assert facebook["files"] == held.pictures + held.videos and facebook["bytes"] > 0
    assert sum(facebook["months"].values()) == facebook["items"]
    assert facebook["first"] <= facebook["last"]


def test_the_box_dashboard_has_a_card_for_each_platform(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "facebook", social_family.facebook, OFF)
    _import(service, "instagram", social_family.instagram, OFF)
    index = (tmp_path / "Box" / "index.html").read_text(encoding="utf-8")
    assert '<a class="ov-box ov-source" href="Social/Facebook/Facebook.html"><span class="k">Facebook</span>' in index
    assert '<a class="ov-box ov-source" href="Social/Instagram/Instagram.html"><span class="k">Instagram</span>' in index
    assert '<span class="badge s-facebook">Facebook</span>' in index


# --- T03: each platform's dashboard page -------------------------------------------------------------


def _page(tmp_path: Path, name: str) -> str:
    return (tmp_path / "Box" / "Social" / name / f"{name}.html").read_text(encoding="utf-8")


def test_facebooks_dashboard_page(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    held = social_family.expected["facebook"]
    _import(service, "facebook", social_family.facebook, OFF)
    page = _page(tmp_path, "Facebook")
    assert "<title>Facebook</title>" in page and '<nav class="sidebar"' in page  # the box's left bar
    totals = dict(re.findall(r'<span class="k">([^<]+)</span><b>([\d,]+)</b>', page))
    assert totals["posts"] == str(held.posts) and totals["pictures"] == str(held.pictures)
    assert totals["videos"] == str(held.videos) and totals["albums"] == str(len(held.albums) + 1)  # and Timeline
    assert totals["friends"] == str(len(held.friends) + len(held.removed_friends))
    assert 'href="Posts/Posts.html"' in page and 'href="Photos/Photos.html"' in page and 'href="Videos/Videos.html"' in page
    assert re.search(r'<a class="album" href="Photos/Photos.html#album-\d+"><img src="../../.data/social/facebook/[0-9a-f]{64}.jpg"', page)
    assert JOAO_ALBUM.replace("'", "&#39;") in page and "Summer (2019)" in page
    assert len(re.findall(r'<a class="album" href="[^"]+"><img src="', page)) == len(held.albums) + 1  # each has its cover, Timeline too
    assert 'class="bar-year"' in page and ">2016<" in page and ">2022<" in page  # posts across the years
    tagged = page.split('aria-label="The people tagged most"', 1)[1].split("</section>", 1)[0]
    assert "Ana Costa" in tagged and "Beatriz Lima" in tagged
    people = page.split('aria-label="Friends"', 1)[1].split("</section>", 1)[0]
    assert "matched" in people and "waiting" in people and 'href="Friends.html"' in people
    for thumb in re.findall(r'src="\.\./\.\./(\.data/social/[^"]+)"', page):
        assert (tmp_path / "Box" / thumb).is_file()


def test_instagrams_dashboard_page(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "instagram", social_family.instagram, OFF)
    page = _page(tmp_path, "Instagram")
    totals = dict(re.findall(r'<span class="k">([^<]+)</span><b>([\d,]+)</b>', page))
    assert totals["followers"] == "4" and "stories" in totals
    assert 'aria-label="Followers"' in page and 'href="Followers.html"' in page


def test_a_box_with_no_conversations_has_a_small_index_leading_to_social(
    social_family: SocialFamily, tmp_path: Path
) -> None:
    quiet = Service(roots=[tmp_path])
    quiet.box_create(str(tmp_path / "Box"), name="Quiet box", owner=family.OWNER.name)
    try:
        _import(quiet, "facebook", social_family.facebook, OFF)
    finally:
        quiet.close()
    index = (tmp_path / "Box" / "index.html").read_text(encoding="utf-8")
    assert 'href="Social/Facebook/Facebook.html"' in index
    page = _page(tmp_path, "Facebook")
    assert 'href="../../index.html"' in page  # its way back, with no left bar to carry it
