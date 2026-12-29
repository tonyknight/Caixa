"""The database's tables: the Schema's conformance checks 1 to 12 and its migrations."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest

from qfoto import schema
from qfoto.errors import QfotoError

NOW = "2026-12-24T08:00:00.000Z"
DOCUMENTS = Path(__file__).resolve().parents[1] / "docs"


def new(version: int = schema.VERSION) -> sqlite3.Connection:
    database = sqlite3.connect(":memory:")
    database.execute("PRAGMA foreign_keys = ON")
    schema.migrate(database, up_to=version)
    return database


def add_photo(database: sqlite3.Connection, path: str = "a.jpg", **values: object) -> int:
    row: dict[str, object] = {
        "file_path": path, "file_name": path.rsplit("/")[-1], "file_type": "jpg", "media_kind": "photo",
        "file_size_bytes": 1, "file_modified_at": NOW, "file_sha256": "a" * 64, "added_at": NOW,
        "last_seen_at": NOW, **values,
    }  # fmt: skip
    names = ", ".join(row)
    marks = ", ".join("?" * len(row))
    done = database.execute(f"INSERT INTO cx_photo ({names}) VALUES ({marks})", list(row.values()))
    return int(done.lastrowid or 0)


def test_1_each_version_loads_and_says_its_number() -> None:
    for version in (1, 2, 3, 4):
        assert new(version).execute("PRAGMA user_version").fetchone() == (version,)


def test_1_older_libraries_are_brought_up_with_nothing_lost() -> None:
    old = new(1)
    photo = add_photo(old, cx_caption="The beach")
    old.execute(
        "INSERT INTO cx_album (album_kind, album_name, created_at) VALUES ('album', 'Summer', ?)",
        (NOW,),
    )
    old.execute(
        "INSERT INTO cx_album_photo (album_id, photo_id, added_at) VALUES (1, ?, ?)", (photo, NOW)
    )
    old.execute("INSERT INTO cx_library VALUES ('id', 1, ?, 'qfoto', '0', NULL)", (NOW,))
    old.commit()
    assert schema.migrate(old) == [2, 3, 4]
    assert old.execute(
        "SELECT original_sha256 = file_sha256, cx_caption FROM cx_photo"
    ).fetchall() == [(1, "The beach")]
    assert old.execute("SELECT count(*) FROM cx_album_photo").fetchone() == (1,)
    assert old.execute("SELECT count(*) FROM cx_smart_album").fetchone() == (0,)
    assert old.execute("SELECT schema_version FROM cx_library").fetchone() == (4,)
    ask = "SELECT live_photo_mark, video_seconds, clip_of, live_photo_read FROM cx_photo"
    ask += " LEFT JOIN cx_photo_status USING (photo_id)"
    assert old.execute(ask).fetchall() == [(None, None, None, None)]
    assert schema.migrate(old) == []  # and again changes nothing


def test_a_migration_that_fails_leaves_the_library_as_it_was(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old = new(1)
    monkeypatch.setattr(
        schema,
        "sql",
        lambda version: "PRAGMA user_version = 2; CREATE TABLE cx_x (y) ; SELECT nonsense;",
    )
    with pytest.raises(sqlite3.OperationalError):
        schema.migrate(old)
    assert old.execute("PRAGMA user_version").fetchone() == (1,)
    assert old.execute("SELECT count(*) FROM sqlite_master WHERE name = 'cx_x'").fetchone() == (0,)


def test_a_library_from_a_newer_qfoto_is_not_touched() -> None:
    newer = new()
    newer.execute("PRAGMA user_version = 99")
    with pytest.raises(QfotoError, match="newer"):
        schema.migrate(newer)


def test_an_old_sqlite_is_refused_in_plain_words() -> None:
    with pytest.raises(QfotoError, match="3.37"):
        schema.check_sqlite((3, 31, 1))
    schema.check_sqlite((3, 37, 0))


def test_2_and_3_every_table_is_cx_and_strict() -> None:
    tables = new().execute(
        "SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()  # fmt: skip
    assert len(tables) == 18
    for name, text in tables:
        assert name.startswith("cx_") and text.rstrip().endswith("STRICT"), name


def test_4_foreign_keys_can_do_what_they_say() -> None:
    database = new()
    for (table,) in database.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'"
    ).fetchall():
        required = {row[1] for row in database.execute(f"PRAGMA table_info({table})") if row[3]}
        for key in database.execute(f"PRAGMA foreign_key_list({table})"):
            column, on_delete = key[3], key[6]
            assert (
                on_delete in ("CASCADE", "RESTRICT")
                if column in required
                else on_delete == "SET NULL"
            )


def test_6_to_8_the_worked_out_dates() -> None:
    database = new()
    cases = [
        (
            "2023-07-04T18:30:05.120",
            "subsecond",
            "+02:00",
            ("2023-07-04T16:30:05.120Z", 2023, 7, 4),
        ),
        ("1975", "year", None, (None, 1975, None, None)),
        ("2024-12-31T23:30:00", "second", "-08:00", ("2025-01-01T07:30:00.000Z", 2024, 12, 31)),
    ]
    for number, (taken, precision, offset, expected) in enumerate(cases):
        photo = add_photo(
            database, f"{number}.jpg", cx_date_taken=taken, cx_date_taken_precision=precision,
            cx_date_taken_utc_offset=offset,
        )  # fmt: skip
        found = database.execute(
            "SELECT cx_date_taken_utc, cx_date_taken_year, cx_date_taken_month, cx_date_taken_day"
            " FROM cx_photo WHERE photo_id = ?", (photo,),
        ).fetchone()  # fmt: skip
        assert found == expected


def test_9_an_import_can_be_forgotten_without_its_photos() -> None:
    database = new()
    database.execute(
        "INSERT INTO cx_import (import_uuid, started_at, how) VALUES ('u', ?, 'import')", (NOW,)
    )
    add_photo(database, import_id=1)
    database.execute("DELETE FROM cx_import")
    assert database.execute("SELECT import_id FROM cx_photo").fetchall() == [(None,)]


def test_10_and_11_albums_survive_a_move_and_a_keyword_keeps_its_comma() -> None:
    database = new()
    photo = add_photo(database)
    database.execute(
        "INSERT INTO cx_album (album_kind, album_name, created_at) VALUES ('album', 'A', ?)", (NOW,)
    )
    database.execute(
        "INSERT INTO cx_album_photo (album_id, photo_id, added_at) VALUES (1, ?, ?)", (photo, NOW)
    )
    database.execute("INSERT INTO cx_keyword (keyword) VALUES ('Smith, John')")
    database.execute("INSERT INTO cx_photo_keyword VALUES (?, 1)", (photo,))
    database.execute("UPDATE cx_photo SET file_path = 'b/a.jpg'")
    assert database.execute("SELECT keywords, albums FROM cx_photo_overview").fetchall() == [
        ("Smith, John", "A")
    ]


@pytest.mark.parametrize(
    "values",
    [
        {
            "cx_date_taken": "2023-07-04",
            "cx_date_taken_precision": "day",
            "cx_date_taken_utc_offset": "2:00",
        },
        {"cx_latitude": 38.7},
        {"media_kind": "audio"},
        {"cx_date_taken": "2023"},
    ],
)
def test_12_wrong_values_are_refused(values: dict[str, object]) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        add_photo(new(), **values)


def test_the_tables_are_word_for_word_the_schema_document() -> None:
    [document] = DOCUMENTS.glob("*qfoto Schema.md")
    blocks = re.findall(r"```sql\n(.*?)```", document.read_text("utf-8"), re.S)
    assert [b for b in blocks if "user_version" in b] == [schema.sql(v) for v in (1, 2, 3, 4)]
