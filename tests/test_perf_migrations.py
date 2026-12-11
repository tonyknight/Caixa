"""Additive SQLite migrations, indexes, WAL mode, and read-only tolerance (PerfPhaseA ticket 20261210-02)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from caixa.box import Box
from caixa.jobs import JobStore
from caixa.library.store import Library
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
