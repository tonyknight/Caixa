"""Full-text search of messages and mail (InterfaceUpdates D20, ticket 12): migration 9 and what
`caixa.textsearch` finds. Synthetic family only."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from caixa import textsearch
from caixa.box import Box
from caixa.collectors.registry import discover
from caixa.master import Master
from caixa.schema import CURRENT_VERSION, MIGRATIONS, apply_migrations

NOW = "2026-12-01T00:00:00+00:00"


def _item(db: sqlite3.Connection, item_id: str, text: str | None, *, kind: str = "text",
          service: str = "WhatsApp", day: str = "2024-03-01") -> None:
    db.execute(
        "INSERT INTO items (id, type, collector, service, conversation, timestamp_utc, text, "
        "content_hash) VALUES (?, ?, 'chattr', ?, 'chat', ?, ?, 'h')",
        (item_id, kind, service, f"{day}T10:00:00+00:00", text),
    )


def _found(master: Master, query: str, **filters: Any) -> list[str]:
    return [h["item_id"] for h in textsearch.search_text(master, query, **filters)]


@pytest.fixture
def master(tmp_path: Path):
    with Master(tmp_path / "caixa.sqlite") as m:
        yield m


def test_the_index_arrived_in_version_9() -> None:
    assert CURRENT_VERSION >= 9 and [v for v, _ in MIGRATIONS][8] == 9


def test_items_already_in_the_box_are_indexed_when_it_migrates(tmp_path: Path) -> None:
    db = sqlite3.connect(tmp_path / "old.sqlite")
    db.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
    for version, sql in MIGRATIONS[:8]:
        db.executescript(sql)
        db.execute("INSERT INTO schema_version VALUES (?, ?)", (version, NOW))
    _item(db, "m1", "Chegámos bem a Lisboa")
    _item(db, "m2", None, kind="media")
    _item(db, "d1", "the text of a document", kind="document", service="")  # indexed by its pages
    db.commit()
    assert apply_migrations(db) == CURRENT_VERSION
    assert [r[0] for r in db.execute("SELECT item_id FROM items_fts")] == ["m1"]


def test_changes_are_kept_by_the_triggers(master: Master) -> None:
    db = master.connection
    _item(db, "a", "the weather is nice")
    assert _found(master, "weather") == ["a"]
    db.execute("UPDATE items SET text = 'rain all week' WHERE id = 'a'")
    assert _found(master, "weather") == [] and _found(master, "rain") == ["a"]
    db.execute("DELETE FROM items WHERE id = 'a'")
    assert _found(master, "rain") == []
    _item(db, "doc", "rain on a document", kind="document", service="")
    assert _found(master, "rain") == []  # the documents have their own index


def test_accents_case_phrases_and_prefixes(master: Master) -> None:
    db = master.connection
    _item(db, "a", "Chegámos bem. The FLIGHT was delayed but the kids slept")
    _item(db, "b", "flight to Lisbon was cheap")
    assert _found(master, "chegamos") == ["a"]  # accents aside
    assert _found(master, "flight DELAYED") == ["a"]  # case aside, every word needed
    assert _found(master, '"flight to lisbon"') == ["b"]  # a phrase
    assert sorted(_found(master, "fli*")) == ["a", "b"]  # a prefix
    assert _found(master, "") == [] and _found(master, '"') == []  # (nothing typed: nothing found)
    assert isinstance(_found(master, "AND OR (NEAR"), list)  # (words FTS5 reads as syntax are no error)
    hit = textsearch.search_text(master, "lisbon")[0]
    assert "[Lisbon]" in hit["snippet"] and hit["date"] == "2024-03-01" and hit["service"] == "WhatsApp"


def test_narrowed_to_an_identity_years_and_sources(master: Master) -> None:
    db = master.connection
    _item(db, "ana", "dinner on Sunday", day="2023-05-01")
    _item(db, "joao", "dinner at eight", service="Mail", kind="email", day="2024-05-01")
    person = master.add_person("Ana Costa")
    db.execute("INSERT INTO item_people (item_id, person_id, role) VALUES ('ana', ?, 'sender')", (person,))
    assert sorted(_found(master, "dinner")) == ["ana", "joao"]
    assert _found(master, "dinner", person=person) == ["ana"]
    assert _found(master, "dinner", years=["2024"]) == ["joao"]
    assert _found(master, "dinner", years=["2023", "2024"], sources=["Mail"]) == ["joao"]
    assert _found(master, "dinner", sources=["Signal"]) == []


def test_reindexing_restores_the_index(master: Master) -> None:
    db = master.connection
    _item(db, "a", "something to find")
    db.execute("DELETE FROM items_fts")
    assert _found(master, "find") == []
    assert textsearch.reindex(master) == 1 and _found(master, "find") == ["a"]


def test_the_command_finds_what_a_box_holds(
    tmp_path: Path, fixture_family: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    from caixa.cli import main

    box = Box.create(tmp_path / "Box", name="Our box")
    chat = fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    discover().get("whatsapp").run(box, chat, {}, lambda step: None)
    capsys.readouterr()  # (what the import said)
    assert main(["search", "lindo", "--box", str(box.root), "--json"]) == 0
    found = json.loads(capsys.readouterr().out)
    assert found["hits"] and "[" in found["hits"][0]["snippet"]
    assert main(["search", "lindo", "--year", "1999", "--box", str(box.root)]) == 0
    assert "Nothing found." in capsys.readouterr().out
    assert main(["search", "lindo", "--person", "Nobody Here", "--box", str(box.root)]) != 0
