"""Additive SQLite migrations, indexes, WAL mode, and read-only tolerance (PerfPhaseA ticket 20261210-02)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from chattr.database_manager import DatabaseManager
from chattr.schema import CURRENT_VERSION as CHATTR_VERSION
from chattr.schema import MIGRATIONS as CHATTR_MIGRATIONS

from caixa.box import Box
from caixa.jobs import JobStore
from caixa.library.store import Library
from caixa.mail.index import SCHEMA as MAIL_SCHEMA
from caixa.mail.index import MailIndex
from caixa.master import Master
from caixa.schema import CURRENT_VERSION, MIGRATIONS

NOW = "2026-12-10T00:00:00+00:00"


def _build_master_at(path: Path, target_version: int) -> None:
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        for version, sql in MIGRATIONS[:target_version]:
            db.executescript(sql)
            db.execute("INSERT INTO schema_version VALUES (?, ?)", (version, NOW))
        db.commit()


def test_master_v10_upgrades_to_v11_with_additive_indexes_and_query_plans(tmp_path: Path) -> None:
    path = tmp_path / "caixa.sqlite"
    _build_master_at(path, 10)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO people (name, created_at) VALUES ('Ana Costa', ?)", (NOW,))
        pid = int(db.execute("SELECT id FROM people").fetchone()[0])
        db.execute(
            "INSERT INTO aliases (person_id, kind, value, normalized, service) "
            "VALUES (?, 'email', 'ana@example.com', 'ana@example.com', 'Mail')",
            (pid,),
        )
        db.execute(
            "INSERT INTO items (id, type, collector, service, timestamp_utc, content_hash) "
            "VALUES ('pdf:1', 'document', 'pdf', 'pdf', ?, 'h1')",
            (NOW,),
        )
        db.commit()

    with Master(path) as master:
        assert master.version == CURRENT_VERSION == 11
        indexes = {
            r[0]
            for r in master.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        assert {
            "aliases_by_normalized",
            "items_by_service",
            "chunks_by_model",
            "document_tags_by_tag",
            "document_fields_by_field",
            "document_runs_by_stage",
            "documents_by_status",
        } <= indexes
        assert master.find_person("ana@example.com", "Mail") == pid
        plan_alias = " ".join(
            str(r[3])
            for r in master.connection.execute(
                "EXPLAIN QUERY PLAN SELECT person_id FROM aliases WHERE normalized = 'ana@example.com'"
            )
        )
        assert "aliases_by_normalized" in plan_alias
        plan_chunks = " ".join(
            str(r[3])
            for r in master.connection.execute(
                "EXPLAIN QUERY PLAN SELECT item_id FROM chunks WHERE embedding_model = 'm'"
            )
        )
        assert "chunks_by_model" in plan_chunks


def test_unmigrated_v10_master_opens_read_only_while_v9_is_rejected(tmp_path: Path) -> None:
    v10 = tmp_path / "v10.sqlite"
    _build_master_at(v10, 10)
    with sqlite3.connect(v10) as db:
        db.execute("INSERT INTO people (name, created_at) VALUES ('Ana Costa', ?)", (NOW,))
        db.commit()

    with Master(v10, read_only=True) as master:
        assert master.version == 10
        assert [p.name for p in master.people()] == ["Ana Costa"]

    v9 = tmp_path / "v9.sqlite"
    _build_master_at(v9, 9)
    with pytest.raises(RuntimeError, match="needs updating"):
        Master(v9, read_only=True)


def test_jobstore_uses_wal_and_library_has_proposal_index(tmp_path: Path) -> None:
    jobs = JobStore(tmp_path / "jobs.sqlite")
    jobs.create("refresh", None, None, {})
    with sqlite3.connect(tmp_path / "jobs.sqlite") as db:
        mode = db.execute("PRAGMA journal_mode").fetchone()[0]
    assert str(mode).lower() == "wal"

    box = Box.create(tmp_path / "Box", name="Lib")
    with Library.open(box) as lib:
        indexes = {
            r[0]
            for r in lib.db.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
        }
    assert "proposals_by_state_confidence" in indexes


def _build_chattr_at(path: Path, target_version: int) -> None:
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        for version, sql in CHATTR_MIGRATIONS[:target_version]:
            db.executescript(sql)
            db.execute("INSERT INTO schema_version VALUES (?, ?)", (version, NOW))
        db.commit()


def test_chattr_v6_upgrades_to_v7_with_wal_and_supports_read_only(tmp_path: Path) -> None:
    ro_path = tmp_path / "v6_ro.sqlite"
    _build_chattr_at(ro_path, 6)
    with sqlite3.connect(ro_path) as db:
        db.execute(
            "INSERT INTO conversations (id, service, source_id, type) VALUES ('c1', 'Mail', 't1', 'individual')"
        )
        db.execute(
            "INSERT INTO messages (id, conversation_id, timestamp_utc, content_hash) "
            "VALUES ('m1', 'c1', ?, 'h1')",
            (NOW,),
        )
        db.execute(
            "INSERT INTO attachments (sha256, message_id, original_filename, size) "
            "VALUES ('sha1', 'm1', 'a.png', 100)"
        )
        db.commit()

    # Un-migrated v6 database opens cleanly under read_only=True without migrating or creating WAL
    with DatabaseManager(ro_path, read_only=True) as ro_db:
        assert ro_db.conn is not None
        ver = ro_db.conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        assert ver == 6
        assert ro_db.conn.execute("SELECT COUNT(*) FROM attachments").fetchone()[0] == 1
        with pytest.raises(sqlite3.OperationalError):
            ro_db.conn.execute("DELETE FROM attachments")

    # Writable open migrates v6 -> v7, enables WAL, and adds attachment indexes
    rw_path = tmp_path / "v6_rw.sqlite"
    rw_path.write_bytes(ro_path.read_bytes())
    with DatabaseManager(rw_path) as rw_db:
        assert rw_db.conn is not None
        ver = rw_db.conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        assert ver == CHATTR_VERSION == 7
        mode = rw_db.conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert str(mode).lower() == "wal"
        indexes = {
            r[0]
            for r in rw_db.conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
        }
        assert {"attachments_by_message", "attachments_by_sha"} <= indexes
        assert rw_db.conn.execute("SELECT COUNT(*) FROM attachments").fetchone()[0] == 1


def test_mail_index_v4_adds_indexes_in_place_without_dropping_rows(tmp_path: Path) -> None:
    path = tmp_path / "mail_index.sqlite"
    old_schema = "\n".join(
        line
        for line in MAIL_SCHEMA.splitlines()
        if "mails_by_sha256" not in line and "mails_by_sender_address" not in line
    )
    with sqlite3.connect(path) as db:
        db.executescript(old_schema)
        db.execute("INSERT INTO meta (key, value) VALUES ('schema', '4')")
        db.execute(
            "INSERT INTO sources (path, member, kind, account, size, mtime_ns, status, mails) "
            "VALUES ('/tmp/a.mbox', '', 'original', 'Gmail', 100, 1, 'read', 1)"
        )
        db.execute(
            "INSERT INTO mails (source_id, position, offset, length, sha256, sender_address) "
            "VALUES (1, 0, 0, 50, 'deadbeef', 'ana@example.com')"
        )
        db.commit()

    with MailIndex(path) as index:
        assert index.connection.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 1
        assert index.connection.execute("SELECT COUNT(*) FROM mails").fetchone()[0] == 1
        mode = index.connection.execute("PRAGMA journal_mode").fetchone()[0]
        assert str(mode).lower() == "wal"
        indexes = {
            r[0]
            for r in index.connection.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
        }
        assert {"mails_by_sha256", "mails_by_sender_address"} <= indexes
