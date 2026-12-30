"""Notes in the master database (Istanbul/Obsidian, D3; R10)."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

import pytest

from caixa import textsearch
from caixa.master import Master
from caixa.obsidian import store
from caixa.obsidian.dates import When
from caixa.obsidian.reading import read
from caixa.obsidian.store import Kept, VaultRow
from caixa.schema import CURRENT_VERSION, MIGRATIONS, apply_migrations

DAY = When(datetime(2020, 8, 21, tzinfo=timezone.utc), "day")


@pytest.fixture
def master(tmp_path: Path) -> Iterator[Master]:
    with Master(tmp_path / "caixa.sqlite") as one:
        yield one


def kept(path: str, text: str = "x", **said: Any) -> Kept:
    data = text.encode()
    return Kept(note=read(data, path), sha256=f"sha of {text}", written=DAY, by="property", **said)


def vault(master: Master, name: str = "My Vault") -> VaultRow:
    return next((one for one in store.vaults(master) if one.name == name), None) or store.add_vault(
        master, name, "folder", f"/there/{name}"
    )


def save(master: Master, *notes: Kept, name: str = "My Vault") -> tuple[store.Stored, list[tuple[str, str, int]]]:
    """Save these as all notes of the vault, with the ids that those of the same path have; and what the change log says of it."""
    db, one = master.connection, vault(master, name)
    known = {path: item for item, path in db.execute("SELECT item_id, path FROM notes WHERE vault_id = ?", (one.id,))}
    since = db.execute("SELECT COALESCE(MAX(change), 0) FROM change_log").fetchone()[0]
    stored = store.save(master, one, [replace(n, id=n.id or known.get(n.note.path)) for n in notes], None)
    paths = {**{item: path for path, item in known.items()}, **dict(db.execute("SELECT item_id, path FROM notes"))}
    return stored, sorted((paths[c.item_id], c.operation, c.version) for c in master.changes(since))


def item_of(master: Master, path: str) -> str:
    return str(master.connection.execute("SELECT item_id FROM notes WHERE path = ?", (path,)).fetchone()[0])


def links(master: Master, path: str) -> list[tuple[str, Optional[str]]]:
    rows = master.connection.execute(
        "SELECT l.target, n.path FROM note_links l LEFT JOIN notes n ON n.item_id = l.to_item_id WHERE l.item_id = ? ORDER BY l.position",
        (item_of(master, path),),
    )
    return [(str(target), to) for target, to in rows]


def test_a_box_of_the_version_before_gets_the_tables_and_loses_nothing(tmp_path: Path) -> None:
    db = sqlite3.connect(tmp_path / "old.sqlite", isolation_level=None)
    db.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
    for version, sql in MIGRATIONS[:13]:
        db.executescript(sql)
        db.execute("INSERT INTO schema_version VALUES (?, '')", (version,))
    db.execute(
        "INSERT INTO items (id, type, collector, timestamp_utc, text, content_hash) VALUES ('a', 'message', 'm', '2020', 'hello', 'h')"
    )
    assert apply_migrations(db) == CURRENT_VERSION >= 14
    assert db.execute("SELECT text FROM items").fetchall() == [("hello",)]
    tables = {name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"note_vaults", "notes", "note_links", "note_tags"} <= tables
    db.close()


def test_a_note_is_an_item_that_the_search_finds(master: Master) -> None:
    text = (
        "---\naliases: [The boat]\nowner: '[[Ana Cruz]]'\ntags: Lake\n---\nOn [[Winter|the ice]] with [[plan.pdf]] #boat/repairs"
    )
    stored, logged = save(
        master, kept("Projects/Boat.md", text, changed=datetime(2021, 2, 3, 4, 5, tzinfo=timezone.utc), versions=3)
    )
    assert (stored.inserted, logged) == (1, [("Projects/Boat.md", "insert", 1)])
    row = dict(master.connection.execute("SELECT * FROM items").fetchone())
    assert {name: row[name] for name in ("type", "collector", "service", "conversation", "privacy", "timestamp_utc", "time_precision", "version")} == {
        "type": "note", "collector": "obsidian", "service": "Obsidian", "conversation": "My Vault", "privacy": "private",
        "timestamp_utc": "2020-08-21T00:00:00+00:00", "time_precision": "day", "version": 1,
    }  # fmt: skip
    assert (row["file_path"], row["anchor"]) == ("Obsidian/index.html", "#vault=My%20Vault&note=Projects/Boat")
    assert row["text"] == "Boat\nThe boat\nOn the ice with plan.pdf #boat/repairs"
    note = dict(master.connection.execute("SELECT * FROM notes").fetchone())
    assert (note["path"], note["title"], json.loads(note["aliases"]), note["written_by"], note["versions"], note["gone_at"]) == (
        "Projects/Boat.md", "Boat", ["The boat"], "property", 3, None,
    )  # fmt: skip
    assert json.loads(note["properties"])["owner"] == "[[Ana Cruz]]" and note["changed_at"] == "2021-02-03T04:05:00+00:00"
    said = master.connection.execute("SELECT target, name, file, shown, property FROM note_links ORDER BY position").fetchall()
    assert [tuple(one) for one in said] == [
        ("Ana Cruz", "ana cruz", 0, "Ana Cruz", "owner"), ("Winter", "winter", 0, "the ice", None), ("plan.pdf", None, 1, "plan.pdf", None),
    ]  # fmt: skip
    assert [tuple(r) for r in master.connection.execute("SELECT tag, folded, source FROM note_tags ORDER BY position")] == [
        ("Lake", "lake", "property"), ("boat/repairs", "boat/repairs", "text"),
    ]  # fmt: skip
    assert [hit["id"] for hit in found(master, "repairs")] == [row["id"]] and not found(master, "winter")


def found(master: Master, words: str) -> list[dict[str, Any]]:
    rows = master.connection.execute("SELECT item_id AS id FROM items_fts WHERE items_fts MATCH ?", (words,))
    return [dict(row) for row in rows]


def test_saving_the_same_again_changes_nothing(master: Master) -> None:
    notes = [kept("A.md", "[[B]] #x"), kept("B.md", "[[C]]")]
    save(master, *notes)
    stored, logged = save(master, *notes)
    assert logged == [] and (stored.inserted, stored.updated, stored.linked, stored.deleted, stored.unchanged) == (0, 0, 0, 0, 2)


def test_what_changed_has_one_line_each_in_the_change_log(master: Master) -> None:
    a, b, c, d = kept("A.md", "[[New]]"), kept("B.md", "[[A]]"), kept("C.md", "words"), kept("D.md", "[[C]]")
    save(master, a, b, c, d)
    first = item_of(master, "A.md")
    stored, logged = save(master, a, kept("B.md", "[[A]] and more"), d, kept("New.md"))
    assert logged == [
        ("A.md", "link", 1),
        ("B.md", "update", 2),
        ("C.md", "delete", 1),
        ("D.md", "link", 1),
        ("New.md", "insert", 1),
    ]
    assert (stored.inserted, stored.updated, stored.linked, stored.deleted, stored.unchanged) == (1, 1, 2, 1, 0)
    assert links(master, "A.md") == [("New", "New.md")] and links(master, "D.md") == [("C", None)]
    assert item_of(master, "A.md") == first and not found(master, "words")
    assert master.connection.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 4


def test_a_moved_note_is_the_same_note(master: Master) -> None:
    save(master, kept("Boat.md", "a"), kept("Lake.md", "[[Boat]]"))
    boat = item_of(master, "Boat.md")
    stored, logged = save(master, kept("Projects/Boat.md", "a", id=boat), kept("Lake.md", "[[Boat]]"))
    assert logged == [("Projects/Boat.md", "update", 2)] and stored.updated == 1
    assert item_of(master, "Projects/Boat.md") == boat and links(master, "Lake.md") == [("Boat", "Projects/Boat.md")]
    anchor = master.connection.execute("SELECT anchor FROM items WHERE id = ?", (boat,)).fetchone()[0]
    assert anchor == "#vault=My%20Vault&note=Projects/Boat"
    save(master, kept("Projects/Boat.md", "a", id=boat), kept("Boat.md", "another"))
    assert item_of(master, "Boat.md") != boat == item_of(master, "Projects/Boat.md")


def test_two_notes_change_names_with_each_other(master: Master) -> None:
    save(master, kept("A.md", "one"), kept("B.md", "two"))
    a, b = item_of(master, "A.md"), item_of(master, "B.md")
    _stored, logged = save(master, kept("B.md", "one", id=a), kept("A.md", "two", id=b))
    assert (item_of(master, "B.md"), item_of(master, "A.md")) == (a, b) and [one[1] for one in logged] == ["update", "update"]


def test_a_note_that_is_gone_and_comes_back(master: Master) -> None:
    save(master, kept("A.md"))
    _stored, logged = save(master, kept("A.md", gone="2023-01-01T00:00:00+00:00"))
    assert logged == [("A.md", "update", 2)]
    assert save(master, kept("A.md", gone="2023-05-05T00:00:00+00:00"))[1] == []  # (it stays gone since when it was)
    assert master.connection.execute("SELECT gone_at FROM notes").fetchone()[0] == "2023-01-01T00:00:00+00:00"
    assert save(master, kept("A.md"))[1] == [("A.md", "update", 3)]


def test_a_date_that_changed_and_people_who_are_linked(master: Master) -> None:
    save(master, kept("A.md"), kept("B.md"))
    ana = master.add_person("Ana Cruz")
    master.connection.execute("INSERT INTO item_people VALUES (?, ?, 'mentioned')", (item_of(master, "B.md"), ana))
    year = When(datetime(2019, 1, 1, tzinfo=timezone.utc), "year")
    assert save(master, replace(kept("A.md"), written=year, by="name"))[1] == [("A.md", "update", 2), ("B.md", "delete", 1)]
    assert master.connection.execute("SELECT time_precision FROM items").fetchone()[0] == "year"
    assert master.connection.execute("SELECT COUNT(*) FROM item_people").fetchone()[0] == 0


def test_links_within_a_note_and_to_the_note_itself_name_nobody(master: Master) -> None:
    save(
        master,
        kept("People/Ana Cruz.md", "# Life\n[[#Life]] [[Ana Cruz]] [[ana cruz|she]]"),
        kept("B.md", "[[People/ana cruz.md|Mum]] [[Boat/Teo Cruz]]"),
    )
    names = master.connection.execute(
        "SELECT l.name FROM note_links l JOIN notes n USING (item_id) ORDER BY n.path, l.position"
    ).fetchall()
    assert [one[0] for one in names] == ["ana cruz", "teo cruz", None, None, None]


def test_two_vaults_with_notes_of_the_same_name(master: Master) -> None:
    save(master, kept("A.md", "[[B]]"), kept("B.md"))
    save(master, kept("A.md", "[[B]]"), name="Other")
    assert store.counts(master) == {"My Vault": 2, "Other": 1}
    other = vault(master, "Other")
    assert master.connection.execute("SELECT COUNT(*) FROM note_links WHERE to_item_id IS NULL").fetchone()[0] == 1
    assert store.remove_vault(master, other) == 1
    assert [one.name for one in store.vaults(master)] == ["My Vault"] and store.counts(master) == {"My Vault": 2}


def test_a_vaults_row_is_kept_up_to_date(master: Master) -> None:
    one = vault(master)
    store.update_vault(
        master, replace(one, kind="repository", branch="main", source_commit="a", commit="b", strict=True, daily="YYYY")
    )
    [again] = store.vaults(master)
    assert (again.kind, again.branch, again.source_commit, again.commit, again.strict, again.daily) == (
        "repository",
        "main",
        "a",
        "b",
        True,
        "YYYY",
    )
    assert again.id == one.id and again.updated_at >= one.updated_at


def test_a_box_that_is_only_read_and_has_no_such_tables_has_no_vaults(tmp_path: Path) -> None:
    db = sqlite3.connect(tmp_path / "old.sqlite")
    assert not store.ready(db)
    assert textsearch is not None
