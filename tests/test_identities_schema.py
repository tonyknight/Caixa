"""Migration 8: identity kinds, the `author` and `named` roles, and found names (InterfaceUpdates,
ticket 20261130-02)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest

from caixa.master import Master
from caixa.schema import CURRENT_VERSION, MIGRATIONS, apply_migrations

NOW = datetime(2026, 11, 30, tzinfo=timezone.utc).isoformat()


def _columns(db: sqlite3.Connection, table: str) -> set[str]:
    return {r[1] for r in db.execute(f"PRAGMA table_info({table})")}


def _item(db: sqlite3.Connection, item_id: str, kind: str, collector: str) -> None:
    db.execute(
        "INSERT INTO items (id, type, collector, timestamp_utc, content_hash) "
        "VALUES (?, ?, ?, '2024-11-30T00:00:00+00:00', 'h')",
        (item_id, kind, collector),
    )


def _person(db: sqlite3.Connection, name: str) -> int:
    cursor = db.execute("INSERT INTO people (name, created_at) VALUES (?, ?)", (name, NOW))
    return int(cursor.lastrowid or 0)


def test_identities_arrived_in_version_8() -> None:
    assert CURRENT_VERSION >= 8 and [v for v, _ in MIGRATIONS][7] == 8


def test_a_new_master_has_kinds_and_found_names(tmp_path: Path) -> None:
    with Master(tmp_path / "caixa.sqlite") as master:
        db = master.connection
        assert "kind" in _columns(db, "people")
        assert {"id", "name", "normalized", "source", "status", "person_id"} <= _columns(
            db, "found_names"
        )
        assert {"found_name_id", "item_id", "role"} <= _columns(db, "found_name_items")
        ana = _person(db, "Ana Costa")
        assert db.execute("SELECT kind FROM people WHERE id = ?", (ana,)).fetchone()[0] == "person"


def test_the_checks(tmp_path: Path) -> None:
    with Master(tmp_path / "caixa.sqlite") as master:
        db = master.connection
        bank = _person(db, "Banco Atlântico")
        db.execute("UPDATE people SET kind = 'business' WHERE id = ?", (bank,))
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE people SET kind = 'spaceship' WHERE id = ?", (bank,))
        _item(db, "pdf:abc", "document", "pdf")
        for role in ("author", "named"):
            db.execute(
                "INSERT INTO item_people (item_id, person_id, role) VALUES ('pdf:abc', ?, ?)",
                (bank, role),
            )
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO item_people (item_id, person_id, role) VALUES ('pdf:abc', ?, 'fan')",
                (bank,),
            )
        insert = (
            "INSERT INTO found_names (name, normalized, source, created_at) VALUES (?, ?, ?, ?)"
        )
        db.execute(insert, ("Banco Atlântico SA", "banco atlantico sa", "author", NOW))
        db.execute(insert, ("Banco Atlântico SA", "banco atlantico sa", "filename_tag", NOW))
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(insert, ("BANCO ATLANTICO SA", "banco atlantico sa", "author", NOW))
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(insert, ("Somebody", "somebody", "rumour", NOW))


def test_a_version_7_master_is_migrated(tmp_path: Path) -> None:
    """Every link is kept; a document's `sender` becomes its `author`, a message's stays."""
    path = tmp_path / "caixa.sqlite"
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        for version, sql in MIGRATIONS[:7]:
            db.executescript(sql)
            db.execute("INSERT INTO schema_version VALUES (?, ?)", (version, NOW))
        ana = _person(db, "Ana Costa")
        _item(db, "imessage:1", "message", "imessage")
        _item(db, "pdf:abc", "document", "pdf")
        db.execute(
            "INSERT INTO documents (item_id, format, original_filename, source_sha256, size, "
            "created_at, updated_at) VALUES ('pdf:abc', 'pdf', 'a.pdf', 'abc', 10, ?, ?)",
            (NOW, NOW),
        )
        db.executemany(
            "INSERT INTO item_people (item_id, person_id, role) VALUES (?, ?, ?)",
            [("imessage:1", ana, "sender"), ("imessage:1", ana, "recipient"),
             ("pdf:abc", ana, "sender"), ("pdf:abc", ana, "mentioned")],
        )  # fmt: skip
    with sqlite3.connect(path) as db:
        assert apply_migrations(db) == CURRENT_VERSION
        links = set(db.execute("SELECT item_id, person_id, role FROM item_people"))
        assert links == {
            ("imessage:1", ana, "sender"), ("imessage:1", ana, "recipient"),
            ("pdf:abc", ana, "author"), ("pdf:abc", ana, "mentioned"),
        }  # fmt: skip
        assert db.execute("SELECT kind FROM people WHERE id = ?", (ana,)).fetchone()[0] == "person"
        indexes = {r[1] for r in db.execute("PRAGMA index_list(item_people)")}
        assert "item_people_by_person" in indexes


# --- The new roles and found names in use (T02) ---------------------------------------------------


def _found(db: sqlite3.Connection, name: str, person: int | None, status: str) -> int:
    cursor = db.execute(
        "INSERT INTO found_names (name, normalized, source, status, person_id, created_at) "
        "VALUES (?, ?, 'author', ?, ?, ?)",
        (name, name.casefold(), status, person, NOW),
    )
    return int(cursor.lastrowid or 0)


def test_a_person_has_a_kind(tmp_path: Path) -> None:
    with Master(tmp_path / "caixa.sqlite") as master:
        bank = _person(master.connection, "Banco Atlântico")
        master.connection.execute("UPDATE people SET kind = 'business' WHERE id = ?", (bank,))
        kinds = {p.name: p.kind for p in master.people()}
        assert kinds["Banco Atlântico"] == "business"


def test_deleting_an_item_takes_its_found_names_links(tmp_path: Path) -> None:
    with Master(tmp_path / "caixa.sqlite") as master:
        db = master.connection
        _item(db, "pdf:abc", "document", "pdf")
        found = _found(db, "Notário Silva", None, "pending")
        db.execute(
            "INSERT INTO found_name_items (found_name_id, item_id, role) VALUES (?, 'pdf:abc', "
            "'author')",
            (found,),
        )
        master.delete_items(["pdf:abc"])
        assert db.execute("SELECT COUNT(*) FROM found_name_items").fetchone()[0] == 0


def test_merging_moves_found_names_and_forgetting_puts_them_back(tmp_path: Path) -> None:
    with Master(tmp_path / "caixa.sqlite") as master:
        db = master.connection
        short, full = _person(db, "Banco Atl"), _person(db, "Banco Atlântico")
        found = _found(db, "Banco Atlântico SA", short, "matched")
        master.merge_people(short, full)
        row = db.execute("SELECT person_id, status FROM found_names WHERE id = ?", (found,))
        assert tuple(row.fetchone()) == (full, "matched")
        master.delete_person(full)
        row = db.execute("SELECT person_id, status FROM found_names WHERE id = ?", (found,))
        assert tuple(row.fetchone()) == (None, "pending")
