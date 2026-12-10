"""The Instagram reader (Social, ticket 20261210-04, R2, D2, D10)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from caixa.collectors.inputs import InputError, unpack
from caixa.social import instagram
from caixa.social.model import Export
from social_family import SocialFamily


@pytest.fixture(scope="module")
def export(social_family: SocialFamily) -> Export:
    return instagram.read(instagram.find_roots(social_family.instagram))


def test_it_keeps_what_the_export_holds(export: Export, social_family: SocialFamily) -> None:
    held = social_family.expected["instagram"]
    assert export.platform == "instagram"
    assert sum(1 for p in export.posts if p.kind == "post") == held.posts
    assert sum(1 for p in export.posts if p.kind == "story") == held.stories
    assert sum(1 for p in export.posts if p.kind == "archived") == held.archived
    assert dict(export.left_out) == {k: v for k, v in held.left_out.items() if v}
    assert len(export.pictures()) == held.pictures and len(export.videos()) == held.videos
    assert sorted({t for p in export.posts for t in p.tags}) == sorted(held.tags)
    followers = sorted(c.username or "" for c in export.connections if c.relation == "follower")
    following = sorted(c.username or "" for c in export.connections if c.relation == "following")
    assert followers == sorted(held.followers) and following == sorted(held.following)
    assert sum(1 for p in export.posts if p.cross_post) == held.cross_posts
    assert export.threads == held.threads


def test_both_post_schemas(export: Export) -> None:
    douro = next(p for p in export.posts if p.caption == "O Douro ao fim da tarde")
    assert douro.media == ["18103695548346524", "18103695548346525"]  # a carousel, in its order
    assert douro.latitude == pytest.approx(41.1579) and douro.longitude == pytest.approx(-7.7860)
    assert douro.cross_post == "Facebook" and douro.tags == ["rui.pereira.example"]
    view = next(p for p in export.posts if p.caption == "Vista do Douro — que vista!")  # mended
    assert export.media[view.media[0]].latitude == pytest.approx(41.1621)
    snow = next(p for p in export.posts if p.caption == "Neve! ❄️")  # posts_1.json: media schema
    assert export.media[snow.media[0]].kind == "video"
    quiet = next(p for p in export.posts if p.media == ["17970275481168476"])
    assert quiet.caption == "" and quiet.timestamp > 0


def test_caixas_own_albums(export: Export) -> None:
    albums = {a.name: a for a in export.albums}
    assert set(albums) == {"Posts", "Stories", "Archived", "Profile pictures"}
    assert {a.kind for a in albums.values()} == {"posts", "stories", "archived", "profile"}
    assert len(albums["Posts"].media) == 4 and albums["Profile pictures"].media == ["17860000000000001"]
    assert all(export.media[v].album is None for v in export.videos())
    assert "17870000000000001" not in export.media  # the repost's picture: left out


def test_no_ip_address_is_kept(export: Export) -> None:
    assert "_ip" not in json.dumps([m.metadata for m in export.media.values()])


def test_found_from_a_folder_inside_it_or_its_zip(social_family: SocialFamily, tmp_path: Path) -> None:
    inside = instagram.find_roots(social_family.instagram / "your_instagram_activity" / "media")
    assert inside == [social_family.instagram]
    from_zip = instagram.read(instagram.find_roots(unpack(social_family.instagram_zip, tmp_path)))
    assert len(from_zip.pictures()) == social_family.expected["instagram"].pictures


def test_posts_in_content_and_stories_in_other_content(social_family: SocialFamily, tmp_path: Path) -> None:
    """Instagram has moved its files between exports: posts in `content/`, stories among the other
    content."""
    root = tmp_path / "instagram-moved"
    shutil.copytree(social_family.instagram, root)
    media = root / "your_instagram_activity" / "media"
    (root / "your_instagram_activity" / "content").mkdir()
    for name in ("posts.json", "posts_1.json"):
        shutil.move(str(media / name), str(root / "your_instagram_activity" / "content" / name))
    stories = json.loads((media / "stories.json").read_text(encoding="utf-8"))["ig_stories"]
    (media / "stories.json").unlink()
    (media / "other_content.json").write_text(json.dumps({"ig_other_media": stories}), encoding="utf-8")
    export = instagram.read(instagram.find_roots(root))
    assert sum(1 for p in export.posts if p.kind == "post") == 4
    assert sum(1 for p in export.posts if p.kind == "story") == 2


def test_the_wrong_export_is_named(social_family: SocialFamily, tmp_path: Path) -> None:
    with pytest.raises(InputError, match="Facebook"):
        instagram.find_roots(social_family.facebook)
    with pytest.raises(InputError, match="Instagram"):
        instagram.find_roots(tmp_path)
