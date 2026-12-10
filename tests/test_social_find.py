"""Find and identity pages (Social, ticket 20261210-13, R12, D17)."""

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


def test_posts_and_albums_are_found(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    from caixa.box import Box
    from caixa.dashboard import find

    _import(service, "facebook", social_family.facebook, OFF)
    rows = find(Box.open(tmp_path / "Box"))
    posts = [r for r in rows if r["k"] == "post"]
    albums = [r for r in rows if r["k"] == "album"]
    assert len(posts) == social_family.expected["facebook"].posts
    assert len(albums) == len(social_family.expected["facebook"].albums) + 1  # and Timeline
    july = next(r for r in posts if r["n"].startswith("Fourth of July"))
    assert re.fullmatch(r"Social/Facebook/Posts/Posts\.html#post-[\w-]+", july["h"]) and july["s"].startswith("Facebook · 2016")
    page = (tmp_path / "Box" / unquote(july["h"].split("#")[0])).read_text(encoding="utf-8")
    assert f'id="{july["h"].split("#")[1]}"' in page
    mobile = next(r for r in albums if r["n"] == "Mobile uploads")
    assert re.fullmatch(r"Social/Facebook/Photos/Photos\.html#album-\d+", mobile["h"])
    photos = (tmp_path / "Box" / "Social" / "Facebook" / "Photos" / "Photos.html").read_text(encoding="utf-8")
    assert f'id="{mobile["h"].split("#")[1]}"' in photos
    assert "Ana Costa" in july["a"]  # the people tagged are other words it is found by


def test_searching_inside_the_texts_leads_to_the_post(service: Service, social_family: SocialFamily) -> None:
    _import(service, "facebook", social_family.facebook, OFF)
    hits = service.search_text("sparklers")["hits"]
    post = next(h for h in hits if h["service"] == "facebook")
    assert post["file_path"] == "Social/Facebook/Posts/Posts.html" and post["anchor"].startswith("#post-")


# --- T02: the identity's page --------------------------------------------------------------------------


def test_an_identity_tagged_in_posts_has_them_on_its_page(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    _import(service, "facebook", social_family.facebook, OFF)  # (Ana is tagged in the Fourth of July)
    page_path = tmp_path / "Box" / "People" / "Ana Costa" / "Ana Costa.html"
    page = page_path.read_text(encoding="utf-8")
    assert "Social: Facebook (1)" in page
    post = re.search(r'<article class="entry received k-document"[^>]*data-source="facebook".*?</article>', page, re.S).group(0)
    assert '<span class="badge s-facebook">Facebook</span>' in post and "Fourth of July at the lake" in post
    href = re.search(r'<a class="out" href="([^"]+)">Fourth of July', post).group(1)
    target, anchor = href.split("#")
    posts = (page_path.parent / unquote(target)).resolve()
    assert posts.is_file() and f'id="{anchor}"' in posts.read_text(encoding="utf-8")
    assert "Posts they are tagged in" in page
