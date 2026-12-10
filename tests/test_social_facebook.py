"""The Facebook reader (Social, ticket 20261210-03, R2, D2): it finds the export, keeps only the
owner's own photo and video posts and albums, and writes nothing."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from caixa.collectors.inputs import InputError, unpack
from caixa.social import facebook
from caixa.social.model import Export
from social_family import JOAO_ALBUM, SocialFamily


@pytest.fixture(scope="module")
def export(social_family: SocialFamily) -> Export:
    return facebook.read(facebook.find_roots(social_family.facebook))


def _snapshot(folder: Path) -> dict[str, tuple[int, int]]:
    return {p.relative_to(folder).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in folder.rglob("*")}  # fmt: skip


def test_it_keeps_what_the_export_holds(export: Export, social_family: SocialFamily) -> None:
    held = social_family.expected["facebook"]
    assert export.platform == "facebook" and export.owner == "Maria Costa"
    assert len(export.posts) == held.posts
    assert dict(export.left_out) == held.left_out
    assert len(export.pictures()) == held.pictures and len(export.videos()) == held.videos
    own = sorted(a.name for a in export.albums if a.kind != "timeline")
    assert own == sorted(held.albums)
    timeline = [a for a in export.albums if a.kind == "timeline"]
    assert len(timeline) == 1 and timeline[0].name == "Timeline"
    assert len(timeline[0].media) == held.timeline
    assert sorted({t for p in export.posts for t in p.tags}) == sorted(held.tags)
    friends = sorted(c.name for c in export.connections if c.relation == "friend")
    removed = sorted(c.name for c in export.connections if c.relation == "removed_friend")
    assert friends == sorted(held.friends) and removed == sorted(held.removed_friends)
    assert sum(1 for p in export.posts if p.cross_post) == held.cross_posts
    assert export.threads == held.threads


def test_text_is_mended(export: Export) -> None:
    assert JOAO_ALBUM in [a.name for a in export.albums]
    captions = [p.caption for p in export.posts]
    assert "Parabéns, João! 40 anos 🎉" in captions and "Dança na cozinha 💃" in captions
    assert any(p.place == "Café Lisboa" for p in export.posts)


def test_kinds_places_and_positions(export: Export) -> None:
    kinds = {p.kind for p in export.posts}
    assert {"post", "checkin", "memory"} <= kinds
    cafe = next(p for p in export.posts if p.kind == "checkin")
    assert cafe.place == "Café Lisboa" and cafe.latitude == pytest.approx(38.7139)
    july = export.media["10154220749953083"]
    assert july.latitude == pytest.approx(44.2795) and july.longitude == pytest.approx(-73.9799)
    assert july.album == "Mobileuploads_491279888082"
    crossed = next(p for p in export.posts if p.cross_post)
    assert crossed.cross_post == "Instagram"
    party = next(p for p in export.posts if len(p.media) == 3)
    assert [export.media[m].path.suffix for m in party.media] == [".jpg", ".heic", ".png"]
    assert party.tags == ["João Costa", "Rui Pereira", "Beatriz Lima"]


def test_one_picture_shown_twice_is_one_picture(export: Export) -> None:
    shown = [p for p in export.posts if "10154220749953083" in p.media]
    assert len(shown) == 2  # the post and the memory that shares it
    assert export.dates()["10154220749953083"] == min(p.timestamp for p in shown)


def test_what_is_left_out_brings_no_pictures(export: Export) -> None:
    for left in ("10171000000000001", "10172000000000001", "10173000000000001"):
        assert left not in export.media  # a reshare's, a post on Ana's timeline's, a page post's
    assert "10154220749953999" in export.media  # in its album, in no post: kept
    assert "10170000000000001" in export.media  # uncategorized: kept, in Timeline
    assert export.media["10170000000000001"].album == "timeline"
    assert export.media["10175000000000002"].kind == "video"  # a video in no post
    assert all(export.media[v].album is None for v in export.videos())


def test_no_ip_address_is_kept(export: Export) -> None:
    text = json.dumps([m.metadata for m in export.media.values()] + [p.metadata for p in export.posts])
    assert "upload_ip" not in text and "192.0.2." not in text


def test_two_albums_of_one_name_stay_two(export: Export) -> None:
    summers = [a for a in export.albums if a.name == "Summer"]
    assert len(summers) == 2 and len({a.source_id for a in summers}) == 2
    assert {a.kind for a in export.albums} >= {"album", "profile", "cover", "timeline"}
    mobile = next(a for a in export.albums if a.name == "Mobile uploads")
    assert mobile.cover == "10154220749953083"


def test_found_from_a_folder_inside_it_or_its_zip(social_family: SocialFamily, tmp_path: Path) -> None:
    inside = facebook.find_roots(social_family.facebook / "your_facebook_activity" / "posts")
    assert inside == [social_family.facebook]
    unpacked = unpack(social_family.facebook_zip, tmp_path)
    from_zip = facebook.read(facebook.find_roots(unpacked))
    assert len(from_zip.posts) == social_family.expected["facebook"].posts
    above = facebook.find_roots(social_family.facebook.parent)  # (the folder holding the exports)
    assert social_family.facebook in above and social_family.facebook_newer in above


def test_an_export_in_parts_is_read_as_one(social_family: SocialFamily, tmp_path: Path) -> None:
    """A large export comes as several zips; each holds some of the folders."""
    first, second = tmp_path / "facebook-part-1", tmp_path / "facebook-part-2"
    shutil.copytree(social_family.facebook, first)
    media = first / "your_facebook_activity" / "posts" / "media"
    (second / "your_facebook_activity" / "posts").mkdir(parents=True)
    shutil.move(str(media), str(second / "your_facebook_activity" / "posts" / "media"))
    export = facebook.read(facebook.find_roots(tmp_path))
    assert len(export.pictures()) == social_family.expected["facebook"].pictures
    assert all(m.path.is_file() for m in export.media.values())


def test_reading_writes_nothing(social_family: SocialFamily) -> None:
    before = _snapshot(social_family.facebook)
    facebook.read(facebook.find_roots(social_family.facebook))
    assert _snapshot(social_family.facebook) == before


def test_the_wrong_export_is_named(social_family: SocialFamily, tmp_path: Path) -> None:
    with pytest.raises(InputError, match="Instagram"):
        facebook.find_roots(social_family.instagram)
    messages_only = tmp_path / "facebook-messages-only"
    shutil.copytree(social_family.facebook / "your_facebook_activity" / "messages",
                    messages_only / "your_facebook_activity" / "messages")  # fmt: skip
    with pytest.raises(InputError, match="messages"):
        facebook.read(facebook.find_roots(messages_only))
    with pytest.raises(InputError, match="Facebook"):
        facebook.find_roots(tmp_path / "nothing-here")
