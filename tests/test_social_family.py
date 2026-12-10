"""The synthetic social exports (Social, ticket 20261210-01): shaped as the maintainer's guide says,
holding every case the readers must handle, and no real data."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterator

import pytest

from social_family import SocialFamily

#: Documentation address ranges (RFC 5737): the only IP addresses a fixture may hold.
TEST_NETS = ("192.0.2.", "198.51.100.", "203.0.113.")


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _uris(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "uri" and isinstance(item, str) and item:
                yield item
            else:
                yield from _uris(item)
    elif isinstance(value, list):
        for item in value:
            yield from _uris(item)


def _mended(text: str) -> str:
    return text.encode("latin-1").decode("utf-8")


# --- Facebook --------------------------------------------------------------------------------------


def test_the_facebook_export_is_laid_out_as_meta_writes_it(social_family: SocialFamily) -> None:
    root = social_family.facebook
    assert root.name.startswith("facebook-")
    posts = root / "your_facebook_activity" / "posts"
    assert isinstance(_json(posts / "your_posts__check_ins__photos_and_videos_1.json"), list)
    assert sorted(p.name for p in (posts / "album").glob("*.json")) == [
        f"{n}.json" for n in range(len(list((posts / "album").glob("*.json"))))
    ]
    for name in ("your_uncategorized_photos.json", "your_videos.json",
                 "posts_on_other_pages_and_profiles.json"):  # fmt: skip
        assert (posts / name).is_file(), name
    activity = root / "your_facebook_activity"
    assert (activity / "comments_and_reactions" / "comments.json").is_file()
    assert (activity / "comments_and_reactions" / "likes_and_reactions_1.json").is_file()
    assert (root / "connections" / "friends" / "your_friends.json").is_file()
    assert (root / "connections" / "friends" / "removed_friends.json").is_file()
    assert list((activity / "messages" / "inbox").glob("*/message_1.json"))


def test_every_file_the_facebook_export_names_is_there(social_family: SocialFamily) -> None:
    root = social_family.facebook
    named = [
        uri
        for path in (root / "your_facebook_activity" / "posts").rglob("*.json")
        for uri in _uris(_json(path))
    ]
    assert named
    for uri in named:
        assert (root / uri).is_file(), uri


def test_the_facebook_export_holds_every_case(social_family: SocialFamily) -> None:
    root = social_family.facebook
    posts_dir = root / "your_facebook_activity" / "posts"
    posts = _json(posts_dir / "your_posts__check_ins__photos_and_videos_1.json")
    titles = [_mended(p.get("title", "")) for p in posts]
    for kind in ("added a new photo.", "new photos.", "updated her status.", "shared a link.",
                 "shared a memory.", "shared a post.", "timeline.", "shared from Instagram.",
                 "added a new video.", "was at", "via Twitter."):  # fmt: skip
        assert any(kind in t for t in titles), kind
    assert any(p.get("tags") for p in posts)
    assert any("place" in str(p) for p in posts)
    assert _json(posts_dir / "posts_on_other_pages_and_profiles.json")
    suffixes = {p.suffix.lower() for p in (posts_dir / "media").rglob("*") if p.is_file()}
    assert {".jpg", ".heic", ".png", ".webp", ".avif", ".gif", ".mp4"} <= suffixes
    albums = [_json(p) for p in (posts_dir / "album").glob("*.json")]
    names = [_mended(a["name"]) for a in albums]
    assert any("'" in n and "ã" in n for n in names)  # an apostrophe and an accent
    assert names.count("Summer") == 2  # two albums of one name, in different years
    in_albums = {photo["uri"] for a in albums for photo in a["photos"]}
    in_posts = set(_uris(posts))
    assert in_albums - in_posts  # a picture in an album and in no post
    raw = (posts_dir / "your_posts__check_ins__photos_and_videos_1.json").read_text(encoding="utf-8")
    assert "\\u00c3" in raw  # Meta's double encoding


def test_a_facebook_picture_says_it_was_taken_before_its_post(social_family: SocialFamily) -> None:
    posts = _json(
        social_family.facebook / "your_facebook_activity" / "posts"
        / "your_posts__check_ins__photos_and_videos_1.json"
    )
    differs = [
        exif["taken_timestamp"]
        for post in posts
        for attachment in post.get("attachments", [])
        for data in attachment.get("data", [])
        for exif in data.get("media", {}).get("media_metadata", {}).get("photo_metadata", {})
        .get("exif_data", [])
        if "taken_timestamp" in exif and exif["taken_timestamp"] != post["timestamp"]
    ]
    assert differs


def test_the_facebook_pictures_are_pictures(social_family: SocialFamily) -> None:
    from PIL import Image

    pillow_heif = pytest.importorskip("pillow_heif")
    pillow_heif.register_heif_opener()
    media = social_family.facebook / "your_facebook_activity" / "posts" / "media"
    for path in media.rglob("*"):
        if path.suffix.lower() in (".jpg", ".heic", ".png", ".webp", ".avif", ".gif"):
            with Image.open(path) as picture:
                picture.load()
                assert picture.size[0] > 8, path


def test_what_the_facebook_export_holds_is_stated(social_family: SocialFamily) -> None:
    held = social_family.expected["facebook"]
    assert held.posts > 0 and held.pictures > 0 and held.videos > 0
    assert set(held.left_out) == {"status", "link", "reshare", "other_profile"}
    assert all(n > 0 for n in held.left_out.values())
    posts = _json(
        social_family.facebook / "your_facebook_activity" / "posts"
        / "your_posts__check_ins__photos_and_videos_1.json"
    )
    others = _json(
        social_family.facebook / "your_facebook_activity" / "posts"
        / "posts_on_other_pages_and_profiles.json"
    )
    assert len(posts) + len(others) == held.posts + sum(held.left_out.values())
    assert len(held.albums) == len(
        list((social_family.facebook / "your_facebook_activity" / "posts" / "album").glob("*.json"))
    )
    assert held.friends and held.removed_friends and held.tags and held.threads == 1


# --- Instagram -------------------------------------------------------------------------------------


def _ig(social_family: SocialFamily, name: str) -> Any:
    return _json(social_family.instagram / "your_instagram_activity" / "media" / name)


def test_the_instagram_export_is_laid_out_as_meta_writes_it(social_family: SocialFamily) -> None:
    root = social_family.instagram
    assert root.name.startswith("instagram-")
    media = root / "your_instagram_activity" / "media"
    for name in ("posts.json", "posts_1.json", "stories.json", "archived_posts.json",
                 "profile_photos.json", "reposts.json"):  # fmt: skip
        assert (media / name).is_file(), name
    activity = root / "your_instagram_activity"
    assert (activity / "comments" / "post_comments_1.json").is_file()
    assert (activity / "likes" / "liked_posts.json").is_file()
    follows = root / "connections" / "followers_and_following"
    assert (follows / "followers_1.json").is_file() and (follows / "following.json").is_file()
    assert list((activity / "messages" / "inbox").glob("*/message_1.json"))
    assert (root / "media" / "posts").is_dir()


def test_every_file_the_instagram_export_names_is_there(social_family: SocialFamily) -> None:
    root = social_family.instagram
    named = [uri for path in (root / "your_instagram_activity" / "media").glob("*.json")
             for uri in _uris(_json(path))]  # fmt: skip
    assert named
    for uri in named:
        assert (root / uri).is_file(), uri


def test_the_instagram_export_holds_every_case(social_family: SocialFamily) -> None:
    posts, older = _ig(social_family, "posts.json"), _ig(social_family, "posts_1.json")
    labels = [v.get("label") for p in posts for v in p["label_values"]]
    assert {"Media", "Caption", "Latitude", "Longitude", "Tagged users"} <= set(labels)
    carousel = [v["media"] for p in posts for v in p["label_values"] if v.get("label") == "Media"]
    assert any(len(m) > 1 for m in carousel)
    assert all("timestamp" not in p and "creation_timestamp" in p for p in older)
    assert any(m["uri"].endswith(".mp4") for p in older for m in p["media"])
    assert "cross_post_source" in json.dumps(posts)
    raw = (social_family.instagram / "your_instagram_activity" / "media" / "posts.json").read_text(
        encoding="utf-8"
    )
    assert "\\u00e2\\u0080\\u0094" in raw  # an em dash, double-encoded as Meta writes it
    assert _ig(social_family, "stories.json")["ig_stories"]
    assert _ig(social_family, "archived_posts.json")["ig_archived_post_media"]
    assert _ig(social_family, "profile_photos.json")["ig_profile_picture"]
    assert _ig(social_family, "reposts.json")


def test_what_the_instagram_export_holds_is_stated(social_family: SocialFamily) -> None:
    held = social_family.expected["instagram"]
    kept = len(_ig(social_family, "posts.json")) + len(_ig(social_family, "posts_1.json"))
    assert held.posts == kept and held.left_out["reshare"] == len(_ig(social_family, "reposts.json"))
    assert held.stories == len(_ig(social_family, "stories.json")["ig_stories"])
    assert held.archived == len(_ig(social_family, "archived_posts.json")["ig_archived_post_media"])
    assert held.followers and held.following and held.tags and held.cross_posts == 1
    assert held.albums == () and held.threads == 1


# --- The newer Facebook export, and the zips -------------------------------------------------------


def test_the_newer_facebook_export_adds_two_posts_and_edits_one(social_family: SocialFamily) -> None:
    older, newer = social_family.expected["facebook"], social_family.expected["facebook_newer"]
    assert newer.posts == older.posts + 2 and newer.pictures == older.pictures + 2
    assert len(newer.edited) == 1 and not older.edited
    name = "your_facebook_activity/posts/your_posts__check_ins__photos_and_videos_1.json"
    before = {p["timestamp"]: p for p in _json(social_family.facebook / name)}
    after = {p["timestamp"]: p for p in _json(social_family.facebook_newer / name)}
    assert set(before) < set(after) and len(after) - len(before) == 2
    changed = [t for t in before if before[t].get("data") != after[t].get("data")]
    assert len(changed) == 1


def test_each_export_is_also_a_zip(social_family: SocialFamily) -> None:
    import zipfile

    for folder, archive in ((social_family.facebook, social_family.facebook_zip),
                            (social_family.instagram, social_family.instagram_zip)):  # fmt: skip
        with zipfile.ZipFile(archive) as opened:
            names = {n for n in opened.namelist() if not n.endswith("/")}
        files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
        assert names == files  # (the export's folders at the top of the zip, as Meta zips them)


# --- Every export ----------------------------------------------------------------------------------


def test_no_real_addresses(social_family: SocialFamily) -> None:
    for root in social_family.roots():
        for path in root.rglob("*.json"):
            text = path.read_text(encoding="utf-8")
            for address in re.findall(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", text):
                assert address.startswith(TEST_NETS), (path, address)
            for email in re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
                assert email.endswith(("@example.com", "@example.org")), (path, email)
