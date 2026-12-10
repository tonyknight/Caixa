"""Migration 10: the social tables, and friends and followers as found names (Social, ticket
20261210-02)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest

from caixa.master import Master
from caixa.schema import CURRENT_VERSION, MIGRATIONS, apply_migrations

NOW = datetime(2026, 12, 10, tzinfo=timezone.utc).isoformat()


def _columns(db: sqlite3.Connection, table: str) -> set[str]:
    return {r[1] for r in db.execute(f"PRAGMA table_info({table})")}


def _item(db: sqlite3.Connection, item_id: str, kind: str, collector: str, text: str = "") -> None:
    db.execute(
        "INSERT INTO items (id, type, collector, timestamp_utc, text, content_hash) "
        "VALUES (?, ?, ?, '2016-07-05T01:30:00+00:00', ?, 'h')",
        (item_id, kind, collector, text or None),
    )


def _found(db: sqlite3.Connection, name: str, source: str) -> int:
    cursor = db.execute(
        "INSERT INTO found_names (name, normalized, source, created_at) VALUES (?, ?, ?, ?)",
        (name, name.casefold(), source, NOW),
    )
    return int(cursor.lastrowid or 0)


def test_social_arrived_in_version_10() -> None:
    assert CURRENT_VERSION >= 10 and [v for v, _ in MIGRATIONS][9] == 10


def test_a_new_master_has_the_social_tables(tmp_path: Path) -> None:
    with Master(tmp_path / "caixa.sqlite") as master:
        db = master.connection
        assert {"id", "platform", "source_id", "name", "description", "folder", "kind",
                "cover_item_id", "modified_at", "first_import_id"} <= _columns(db, "social_albums")  # fmt: skip
        assert {"item_id", "platform", "source_id", "sha256", "kind", "path", "album_id", "taken_at",
                "latitude", "longitude", "width", "height", "thumbnail", "metadata"} <= _columns(
            db, "social_media")  # fmt: skip
        assert {"item_id", "platform", "source_id", "kind", "title", "place", "latitude", "longitude",
                "cross_post", "metadata"} <= _columns(db, "social_posts")  # fmt: skip
        assert {"post_item_id", "media_item_id", "position"} <= _columns(db, "social_post_media")
        assert {"platform", "name", "username", "relation", "since", "found_name_id",
                "first_import_id"} <= _columns(db, "social_connections")  # fmt: skip


def test_the_checks_and_keys(tmp_path: Path) -> None:
    with Master(tmp_path / "caixa.sqlite") as master:
        db = master.connection
        _item(db, "facebook:post:1", "post", "facebook", "Fourth of July at the lake")
        _item(db, "facebook:photo:1", "photo", "facebook")
        album = db.execute(
            "INSERT INTO social_albums (platform, source_id, name, folder, kind) "
            "VALUES ('facebook', 'Mobileuploads_1', 'Mobile uploads', "
            "'Social/Facebook/Photos/Mobile uploads', 'album')"
        ).lastrowid
        db.execute(
            "INSERT INTO social_media (item_id, platform, source_id, sha256, kind, album_id) "
            "VALUES ('facebook:photo:1', 'facebook', '1015', 'abc', 'photo', ?)",
            (album,),
        )
        db.execute(
            "INSERT INTO social_posts (item_id, platform, source_id, kind) "
            "VALUES ('facebook:post:1', 'facebook', '1467678600', 'post')"
        )
        db.execute(
            "INSERT INTO social_post_media VALUES ('facebook:post:1', 'facebook:photo:1', 0)"
        )
        with pytest.raises(sqlite3.IntegrityError):  # one picture, once per platform
            _item(db, "facebook:photo:2", "photo", "facebook")
            db.execute(
                "INSERT INTO social_media (item_id, platform, source_id, sha256, kind) "
                "VALUES ('facebook:photo:2', 'facebook', '1016', 'abc', 'photo')"
            )
        _item(db, "instagram:photo:1", "photo", "instagram")
        db.execute(  # the same bytes in the other platform's export is another picture
            "INSERT INTO social_media (item_id, platform, source_id, sha256, kind) "
            "VALUES ('instagram:photo:1', 'instagram', '1801', 'abc', 'photo')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO social_media (item_id, platform, source_id, sha256, kind) "
                "VALUES ('instagram:photo:1', 'instagram', '1802', 'def', 'painting')"
            )
        for relation in ("friend", "removed_friend", "follower", "following"):
            db.execute(
                "INSERT INTO social_connections (platform, name, relation) VALUES ('facebook', ?, ?)",
                (f"Someone {relation}", relation),
            )
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO social_connections (platform, name, relation) "
                "VALUES ('facebook', 'Somebody', 'enemy')"
            )
        _found(db, "Beatriz Lima", "friend")
        _found(db, "beatriz.lima.example", "follower")
        with pytest.raises(sqlite3.IntegrityError):
            _found(db, "Somebody", "rumour")
        # a caption is found by full-text search, as messages are
        found = [tuple(r) for r in db.execute(
            "SELECT item_id FROM items_fts WHERE items_fts MATCH 'lake'"
        )]
        assert found == [("facebook:post:1",)]
        # an item's social rows go with it
        db.execute("DELETE FROM social_post_media")
        db.execute("DELETE FROM items WHERE id = 'facebook:post:1'")
        assert db.execute("SELECT COUNT(*) FROM social_posts").fetchone()[0] == 0


def test_a_version_9_master_is_migrated_with_its_found_names(tmp_path: Path) -> None:
    """The found names and their links survive the rebuild, with foreign keys on (as Caixa opens a
    master)."""
    path = tmp_path / "caixa.sqlite"
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        for version, sql in MIGRATIONS[:9]:
            db.executescript(sql)
            db.execute("INSERT INTO schema_version VALUES (?, ?)", (version, NOW))
        _item(db, "pdf:abc", "document", "pdf")
        _item(db, "imessage:1", "message", "imessage", "Olá")
        ana = db.execute("INSERT INTO people (name, created_at) VALUES ('Ana Costa', ?)", (NOW,)).lastrowid
        author = _found(db, "Banco Atlântico SA", "author")
        tag = _found(db, "Lisboa", "filename_tag")
        db.execute("UPDATE found_names SET status = 'matched', person_id = ? WHERE id = ?", (ana, tag))
        db.executemany(
            "INSERT INTO found_name_items (found_name_id, item_id, role) VALUES (?, ?, ?)",
            [(author, "pdf:abc", "author"), (tag, "pdf:abc", "tag")],
        )
    with Master(path) as master:
        db = master.connection
        assert master.version == CURRENT_VERSION
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        names = {tuple(r) for r in db.execute("SELECT id, name, source, status, person_id FROM found_names")}
        assert names == {(author, "Banco Atlântico SA", "author", "pending", None),
                         (tag, "Lisboa", "filename_tag", "matched", ana)}  # fmt: skip
        links = {tuple(r) for r in db.execute("SELECT found_name_id, item_id, role FROM found_name_items")}
        assert links == {(author, "pdf:abc", "author"), (tag, "pdf:abc", "tag")}
        # the rebuilt tables keep their keys: a found name's links go with it, as before
        db.execute("DELETE FROM found_names WHERE id = ?", (author,))
        assert db.execute("SELECT COUNT(*) FROM found_name_items").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM items_fts").fetchone()[0] == 1
        assert {r[1] for r in db.execute("PRAGMA index_list(found_names)")} >= {"found_names_by_status"}
        assert {r[1] for r in db.execute("PRAGMA index_list(found_name_items)")} >= {
            "found_name_items_by_item"
        }


def test_migrating_with_apply_migrations_also_works(tmp_path: Path) -> None:
    with sqlite3.connect(tmp_path / "caixa.sqlite") as db:
        assert apply_migrations(db) == CURRENT_VERSION
