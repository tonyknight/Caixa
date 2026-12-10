"""The left bar's Social section (Social, ticket 20261210-08, R7, D11)."""

from __future__ import annotations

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


def _nav(tmp_path: Path) -> str:
    text = (tmp_path / "Box" / "index.html").read_text(encoding="utf-8")
    return text.split('<nav class="sidebar"', 1)[1].split("</nav>", 1)[0]


def _social(tmp_path: Path) -> str:
    return _nav(tmp_path).split('data-section="group-social"', 1)[1].split("</section>", 1)[0]


def test_no_social_section_before_an_import(service: Service, tmp_path: Path) -> None:
    assert "group-social" not in _nav(tmp_path)


def test_facebook_and_its_entries(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    held = social_family.expected["facebook"]
    _import(service, "facebook", social_family.facebook, OFF)  # (the index is drawn again after it)
    social = _social(tmp_path)
    assert (f'<a class="out" href="Social/Facebook/Facebook.html"><span class="dot c-out"></span>Facebook '
            f'<span class="n">{held.posts}</span></a>') in social
    assert 'data-fold="social-facebook"' in social and 'data-fold="social-facebook-photos"' in social
    assert f'href="Social/Facebook/Posts/Posts.html">Posts <span class="n">{held.posts}</span>' in social
    assert f'href="Social/Facebook/Photos/Photos.html">Photos <span class="n">{held.pictures}</span>' in social
    photos = social.split('data-for="social-facebook-photos">', 1)[1].split("</ul>", 1)[0]
    for album in ("Mobile uploads", JOAO_ALBUM.replace("'", "&#39;"), "Summer (2017)", "Summer (2019)", "Timeline"):
        assert f">{album} <span" in photos, album
    assert 'href="Social/Facebook/Photos/Photos.html#album-' in photos
    assert f'href="Social/Facebook/Videos/Videos.html">Videos <span class="n">{held.videos}</span>' in social
    friends = len(held.friends) + len(held.removed_friends)
    assert f'href="Social/Facebook/Friends.html">Friends <span class="n">{friends}</span>' in social
    assert "Social/Instagram" not in social  # (Facebook has an album called Instagram Photos)
    piece = (tmp_path / "Box" / ".caixa" / "sidebar.html").read_text(encoding="utf-8")
    assert "Social/Facebook/Facebook.html" in piece  # (the document pages carry it too)


def test_instagram_and_its_entries(service: Service, social_family: SocialFamily, tmp_path: Path) -> None:
    held = social_family.expected["instagram"]
    _import(service, "instagram", social_family.instagram, OFF)
    social = _social(tmp_path)
    everything = held.posts + held.stories + held.archived
    assert f'Instagram <span class="n">{everything}</span>' in social
    photos = social.split('data-for="social-instagram-photos">', 1)[1].split("</ul>", 1)[0]
    assert [a for a in ("Posts", "Stories", "Archived", "Profile pictures") if f">{a} <span" in photos] == [
        "Posts", "Stories", "Archived", "Profile pictures"]  # fmt: skip
    usernames = len(set(held.followers) | set(held.following))
    assert f'href="Social/Instagram/Followers.html">Followers <span class="n">{usernames}</span>' in social
    assert "Friends.html" not in social
