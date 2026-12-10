"""Storing an export in the master (Social, ticket 20261210-06, R5, D4, D5)."""

from __future__ import annotations

import copy
import json
from datetime import timedelta, timezone
from pathlib import Path

import pytest

from caixa.master import Master
from caixa.social import facebook, filing, store
from caixa.social.model import Export
from social_family import SocialFamily

EAST = timezone(timedelta(hours=-5))


@pytest.fixture(scope="module")
def fb(social_family: SocialFamily) -> Export:
    return facebook.read(facebook.find_roots(social_family.facebook))


def _store(root: Path, master: Master, export: Export) -> store.Stored:
    filed = filing.file_export(root, export, zone=EAST, known=store.known_files(master, export.platform),
                               folders=store.known_folders(master, export.platform))  # fmt: skip
    import_id = master.start_import(export.platform, "test")
    stored = store.store(master, export, filed, import_id, zone=EAST)
    master.finish_import(import_id, stored.inserted, stored.updated, stored.unchanged)
    master.commit()
    return stored


def _count(master: Master, sql: str, *args: object) -> int:
    return int(master.connection.execute(sql, args).fetchone()[0])


def test_an_export_becomes_items_and_social_rows(fb: Export, tmp_path: Path, social_family: SocialFamily) -> None:
    held = social_family.expected["facebook"]
    with Master(tmp_path / "caixa.sqlite") as master:
        stored = _store(tmp_path, master, fb)
        assert stored.inserted == held.posts + held.pictures + held.videos
        assert _count(master, "SELECT COUNT(*) FROM items WHERE type = 'post' AND collector = 'facebook'") == held.posts
        assert _count(master, "SELECT COUNT(*) FROM items WHERE type = 'photo'") == held.pictures
        assert _count(master, "SELECT COUNT(*) FROM items WHERE type = 'video'") == held.videos
        assert _count(master, "SELECT COUNT(*) FROM social_posts") == held.posts
        assert _count(master, "SELECT COUNT(*) FROM social_media WHERE path IS NOT NULL") == held.pictures + held.videos
        assert _count(master, "SELECT COUNT(*) FROM social_albums") == len(fb.albums)
        assert _count(master, "SELECT COUNT(*) FROM social_connections") == len(held.friends) + len(held.removed_friends)
        party = master.connection.execute(
            "SELECT m.source_id FROM social_post_media p JOIN social_media m ON m.item_id = p.media_item_id "
            "JOIN items i ON i.id = p.post_item_id WHERE i.text LIKE 'Parabéns%' ORDER BY p.position"
        ).fetchall()
        assert [r[0] for r in party] == ["10166147566838083", "10166147566838084", "10166147566838085"]
        found = master.connection.execute(
            "SELECT item_id FROM items_fts WHERE items_fts MATCH 'Parabens'"
        ).fetchall()  # (accents aside, as the box's search finds words)
        assert [r[0] for r in found] == [f"facebook:post:{next(p.source_id for p in fb.posts if p.caption.startswith('Parabéns'))}"]


def test_a_post_carries_its_date_place_and_tags(fb: Export, tmp_path: Path) -> None:
    with Master(tmp_path / "caixa.sqlite") as master:
        _store(tmp_path, master, fb)
        july = next(p for p in fb.posts if p.caption.startswith("Fourth of July"))
        item = master.connection.execute(
            "SELECT timestamp_utc, tz_offset_minutes, file_path FROM items WHERE id = ?",
            (f"facebook:post:{july.source_id}",),
        ).fetchone()
        assert item[0] == "2016-07-05T02:30:00+00:00" and item[1] == -300  # 21:30 in the East
        row = master.connection.execute(
            "SELECT kind, place, latitude, metadata FROM social_posts WHERE source_id = ?", (july.source_id,)
        ).fetchone()
        assert row[0] == "post" and json.loads(row[3])["tags"] == ["Ana Costa"]
        cafe = master.connection.execute("SELECT place, latitude FROM social_posts WHERE kind = 'checkin'").fetchone()
        assert cafe[0] == "Café Lisboa" and cafe[1] == pytest.approx(38.7139)
        photo = master.connection.execute(
            "SELECT i.file_path, m.path, m.thumbnail, a.name FROM social_media m JOIN items i ON i.id = m.item_id "
            "JOIN social_albums a ON a.id = m.album_id WHERE m.source_id = '10154220749953083'"
        ).fetchone()
        assert photo[0] == photo[1] == "Social/Facebook/Photos/Mobile uploads/(2016-07-04) 21-30-00.jpg"
        assert photo[2].startswith(".data/social/facebook/") and photo[3] == "Mobile uploads"


def test_storing_again_changes_nothing(fb: Export, tmp_path: Path) -> None:
    with Master(tmp_path / "caixa.sqlite") as master:
        first = _store(tmp_path, master, fb)
        again = _store(tmp_path, master, fb)
        assert (again.inserted, again.updated, again.unchanged) == (0, 0, first.inserted)
        assert store.known_files(master, "facebook") and store.known_folders(master, "facebook")


def test_a_newer_export_adds_the_new_and_updates_the_edited(
    fb: Export, tmp_path: Path, social_family: SocialFamily
) -> None:
    newer = facebook.read(facebook.find_roots(social_family.facebook_newer))
    with Master(tmp_path / "caixa.sqlite") as master:
        _store(tmp_path, master, fb)
        stored = _store(tmp_path, master, newer)
        assert stored.inserted == 4  # two posts, their two pictures
        assert stored.updated == 1  # the caption edited since
        july = next(p for p in newer.posts if p.caption.startswith("Fourth of July"))
        row = master.connection.execute(
            "SELECT text, version FROM items WHERE id = ?", (f"facebook:post:{july.source_id}",)
        ).fetchone()
        assert row[0].endswith("(Ana took this one)") and row[1] == 2
        assert _count(master, "SELECT COUNT(*) FROM change_log WHERE operation = 'update'") == 1


def test_a_picture_back_under_another_id_is_the_same_picture(fb: Export, tmp_path: Path) -> None:
    with Master(tmp_path / "caixa.sqlite") as master:
        _store(tmp_path, master, fb)
        renamed = copy.deepcopy(fb)
        media = renamed.media.pop("10154220749953999")
        media.source_id = "99999999"
        renamed.media["99999999"] = media
        for album in renamed.albums:
            album.media = ["99999999" if k == "10154220749953999" else k for k in album.media]
        stored = _store(tmp_path, master, renamed)
        assert stored.inserted == 0
        assert _count(master, "SELECT COUNT(*) FROM social_media WHERE source_id = '99999999'") == 0
