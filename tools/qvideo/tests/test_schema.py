"""The database's tables, and the Schema that describes them."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest

from qvideo import schema
from qvideo.errors import QvideoError

NOW = "2026-12-25T08:00:00.000Z"
DOCUMENT = Path(__file__).resolve().parents[1] / "docs" / "(2026-12-29) qvideo Schema.md"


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


def video(database: sqlite3.Connection, path: str = "a.mp4", **values: object) -> int:
    row: dict[str, object] = {
        "file_path": path, "file_name": path.rsplit("/")[-1], "file_type": "mp4", "file_size_bytes": 1,
        "file_modified_at": NOW, "file_sha256": "a" * 64, "film_sha256": "b" * 64, "film_bytes": 1, "came_as": path, "added_at": NOW,
        "last_seen_at": NOW, "reader_version": 1, "container": "mp4", "picture_kind": "h264", "plays": "yes",
        "length_seconds": 1.5, "width": 160, "height": 120, **values,
    }  # fmt: skip
    return add(database, "cx_video", **row)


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
    for (column,) in new().execute("SELECT name FROM pragma_table_xinfo('cx_video')"):
        if column.startswith("cx_"):
            assert f"`{column}`" in text, column


def test_foreign_keys_can_do_what_they_say() -> None:
    database = new()
    for table in tables(database):
        needed = {row[1] for row in database.execute(f"PRAGMA table_info({table})") if row[3]}
        for key in database.execute(f"PRAGMA foreign_key_list({table})"):
            wanted = "CASCADE" if key[3] in needed else "SET NULL"
            assert key[6] == wanted, (table, key[3])


def test_a_video_with_all_that_belongs_to_it() -> None:
    database = new()
    lanterns = add(database, "cx_name", name="The Paper Lanterns", name_key="paperlanterns", sort_name="Paper Lanterns, The")  # fmt: skip
    came = add(database, "cx_import", import_uuid="u", started_at=NOW, how="copy", source="/videos")
    one = video(database, cx_title="Salt", import_id=came, cx_date="1983-05")
    add(database, "cx_credit", video_id=one, role="artist", position=1, name_id=lanterns, spelling="Paper Lanterns")  # fmt: skip
    for position, (tag, kind) in enumerate({"Ana Cruz": "person", "Lake House": None}.items(), 1):
        made = add(database, "cx_tag", tag=tag, tag_key=tag, kind=kind)
        add(database, "cx_video_tag", video_id=one, position=position, tag_id=made, spelling=tag)
    add(database, "cx_listening", film_sha256="b" * 64, plays=3, stars=4.5)
    add(database, "cx_play", film_sha256="b" * 64, played_at=NOW)
    seen = database.execute(
        "SELECT cx_title, artists, people, other_tags, cx_date, plays, stars, is_missing FROM cx_video_overview"
    )
    assert seen.fetchall() == [("Salt", "Paper Lanterns", "Ana Cruz", "Lake House", "1983-05", 4, 4.5, 0)]  # fmt: skip
    assert database.execute("SELECT cx_year FROM cx_video").fetchone() == (1983,)
    database.execute("DELETE FROM cx_import")  # an import can be forgotten, and the video stays
    assert database.execute("SELECT import_id FROM cx_video").fetchone() == (None,)
    database.execute(
        "DELETE FROM cx_video"
    )  # with it goes what is only its own, not what the owner did
    left = [
        database.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        for table in ("cx_credit", "cx_video_tag", "cx_listening")
    ]
    assert left == [0, 0, 1]


@pytest.mark.parametrize(
    "wrong",
    [{"cx_date": "May 1976"}, {"cx_time": "noon"}, {"cx_stars": 9}, {"film_sha256": "b"}, {"plays": "maybe"}, {"width": 0}],
)  # fmt: skip
def test_wrong_values_are_refused(wrong: dict[str, object]) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        video(new(), **wrong)


def test_a_newer_vault_and_an_older_sqlite_are_refused_in_plain_words() -> None:
    newer = new()
    newer.execute("PRAGMA user_version = 99")
    with pytest.raises(QvideoError, match="newer qvideo"):
        schema.migrate(newer)
    with pytest.raises(QvideoError, match="3.37"):
        schema.check_sqlite((3, 31, 1))
