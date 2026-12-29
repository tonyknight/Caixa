"""The database's tables, and the Schema that describes them."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from qaudio import schema
from qaudio.database import open_to_look
from qaudio.errors import QaudioError

NOW = "2026-12-25T08:00:00.000Z"
DOCUMENT = Path(__file__).resolve().parents[1] / "docs" / "(2026-12-25) qaudio Schema.md"


def new() -> sqlite3.Connection:
    database = sqlite3.connect(":memory:")
    database.execute("PRAGMA foreign_keys = ON")
    schema.migrate(database)
    return database


def tables(database: sqlite3.Connection) -> dict[str, str]:
    return dict(
        database.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    )


def add(database: sqlite3.Connection, table: str, **values: object) -> int:
    names, marks = ", ".join(values), ", ".join("?" * len(values))
    done = database.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})", [*values.values()])
    return int(done.lastrowid or 0)


def recording(database: sqlite3.Connection, path: str = "a.mp3", **values: object) -> int:
    row: dict[str, object] = {
        "file_path": path, "file_name": path.rsplit("/")[-1], "file_type": "mp3", "file_size_bytes": 1,
        "file_modified_at": NOW, "file_sha256": "a" * 64, "sound_sha256": "b" * 64, "sound_bytes": 1, "plays_as_it_is": 1, "added_at": NOW,
        "last_seen_at": NOW, "reader_version": 1, "sound_kind": "mp3", "length_seconds": 1.5, **values,
    }  # fmt: skip
    return add(database, "cx_recording", **row)


def test_the_tables_are_word_for_word_the_schemas() -> None:
    blocks = re.findall(r"```sql\n(.*?)```", DOCUMENT.read_text("utf-8"), re.S)
    assert blocks == [schema.sql(version) for version in range(1, schema.VERSION + 1)]


def test_every_table_is_cx_strict_and_named_in_the_overview() -> None:
    overview = DOCUMENT.read_text("utf-8").split("## 3.")[1].split("## 4.")[0]
    for name, sql in tables(new()).items():
        assert name.startswith("cx_") and sql.rstrip().endswith("STRICT"), name
        assert f"`{name}`" in overview, name


def test_the_schema_says_where_every_value_of_a_file_comes_from() -> None:
    text = DOCUMENT.read_text("utf-8").split("## 5.")[1].split("## 6.")[0]
    database = new()
    for table in ("cx_recording", "cx_release"):
        for (column,) in database.execute(f"SELECT name FROM pragma_table_info('{table}')"):
            if column.startswith("cx_"):
                assert f"`{column}`" in text, column
    roles = re.search(r"role IN\s*\((.*?)\)", tables(database)["cx_credit"], re.S)
    assert roles
    for role in re.findall(r"'(\w+)'", roles[1]):
        assert f"`{role}`" in text, role


def test_foreign_keys_can_do_what_they_say() -> None:
    database = new()
    for table in tables(database):
        needed = {row[1] for row in database.execute(f"PRAGMA table_info({table})") if row[3]}
        for key in database.execute(f"PRAGMA foreign_key_list({table})"):
            wanted = (
                "CASCADE"
                if key[3] in needed or table in ("cx_about", "cx_portrait")
                else "SET NULL"
            )
            assert key[6] == wanted, (table, key[3])


def test_a_recording_with_all_that_belongs_to_it() -> None:
    database = new()
    lanterns = add(
        database,
        "cx_name",
        name="The Paper Lanterns",
        name_key=" paper lanterns",
        sort_name="Paper Lanterns, The",
    )
    album = add(
        database,
        "cx_release",
        cx_album="Night Ferry",
        album_key=" night ferry",
        release_key="1",
        name_id=lanterns,
    )
    came = add(database, "cx_import", import_uuid="u", started_at=NOW, how="copy", source="/music")
    one = recording(database, cx_title="Salt", release_id=album, import_id=came, cx_date="1976-05")
    add(
        database,
        "cx_credit",
        recording_id=one,
        role="artist",
        position=1,
        name_id=lanterns,
        spelling="Paper Lanterns",
    )
    genre = add(database, "cx_genre", genre="Jazz", genre_key=" jazz")
    add(database, "cx_recording_genre", recording_id=one, genre_id=genre)
    add(database, "cx_listening", sound_sha256="b" * 64, plays=3, stars=4.5)
    add(database, "cx_play", sound_sha256="b" * 64, played_at=NOW)
    seen = database.execute(
        "SELECT cx_title, artists, cx_album, cx_date, genres, plays, stars, is_missing FROM cx_recording_overview"
    )
    assert seen.fetchall() == [
        ("Salt", "Paper Lanterns", "Night Ferry", "1976-05", "Jazz", 4, 4.5, 0)
    ]
    assert database.execute("SELECT cx_year FROM cx_recording").fetchone() == (1976,)

    database.execute("DELETE FROM cx_import")  # an import can be forgotten, and the recording stays
    assert database.execute("SELECT import_id FROM cx_recording").fetchone() == (None,)
    database.execute(
        "DELETE FROM cx_recording"
    )  # with it goes what is only its own, not what the owner did
    counted = {
        table: database.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        for table in tables(database)
    }
    assert (counted["cx_credit"], counted["cx_recording_genre"], counted["cx_listening"]) == (
        0,
        0,
        1,
    )


@pytest.mark.parametrize(
    "wrong",
    [{"cx_date": "May 1976"}, {"cx_track_number": 0}, {"cx_stars": 9}, {"sound_sha256": "b"}, {"length_seconds": "long"}],
)  # fmt: skip
def test_wrong_values_are_refused(wrong: dict[str, object]) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        recording(new(), **wrong)


def test_an_older_vault_keeps_what_it_has() -> None:
    older = sqlite3.connect(":memory:")
    assert schema.migrate(older, up_to=1) == [1]
    add(older, "cx_name", name="Salt", name_key="salt", sort_name="Salt")
    assert schema.migrate(older) == [2] and not schema.migrate(older)
    assert older.execute("SELECT name, cover FROM cx_name").fetchall() == [("Salt", None)]


def test_an_older_vault_that_is_only_looked_at_stays_as_it_is(tmp_path: Path) -> None:
    file = tmp_path / "qaudio.db"
    with closing(sqlite3.connect(file)) as older:
        schema.migrate(older, up_to=1)
        add(older, "cx_name", name="Salt", name_key="salt", sort_name="Salt")
        older.commit()
    before = file.read_bytes()
    with closing(open_to_look(file)) as looked:
        assert looked.execute("SELECT name, cover FROM cx_name").fetchall() == [("Salt", None)]
    assert file.read_bytes() == before and [one.name for one in tmp_path.iterdir()] == ["qaudio.db"]


def test_a_newer_vault_and_an_older_sqlite_are_refused_in_plain_words() -> None:
    newer = new()
    newer.execute("PRAGMA user_version = 99")
    with pytest.raises(QaudioError, match="newer qaudio"):
        schema.migrate(newer)
    with pytest.raises(QaudioError, match="3.37"):
        schema.check_sqlite((3, 31, 1))
