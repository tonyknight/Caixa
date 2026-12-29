"""The canonical dump of a library's database (Schema, section 10): the same for any program that
read the same photos. Tables in name order, rows by their natural key, those keys in place of ids.
"""

from __future__ import annotations

import sqlite3
from typing import Any, Iterable

Dump = dict[str, list[dict[str, Any]]]

RECORDED = {"added_at", "last_seen_at", "metadata_read_at", "thumbnail_made_at", "created_at"}
KEYS = {
    "photo_id": ("cx_photo", "file_path"),
    "clip_of": ("cx_photo", "file_path"),
    "keyword_id": ("cx_keyword", "keyword"),
    "tag_id": ("cx_tag", "tag_path"),
    "parent_tag_id": ("cx_tag", "tag_path"),
    "person_id": ("cx_person", "person_name"),
    "album_id": ("cx_album", "album_name"),
    "parent_album_id": ("cx_album", "album_name"),
}
LEFT_OUT = {"cx_library", "cx_import", "cx_scan_history"}


def dump(database: sqlite3.Connection, without: Iterable[str] = ()) -> Dump:
    """`without` names more columns to leave out, such as `file_sha256`."""
    out = RECORDED | {"region_id", "sidecar_id", "smart_album_id", "import_id"} | set(without)
    names = {
        column: dict(database.execute(f"SELECT {table[3:]}_id, {key} FROM {table}"))
        for column, (table, key) in KEYS.items()
    }
    result: Dump = {}
    listed = "SELECT name FROM sqlite_schema WHERE type = 'table' AND name GLOB 'cx_*'"
    for table in sorted({name for (name,) in database.execute(listed)} - LEFT_OUT):
        ask = database.execute(f"SELECT * FROM {table}")
        columns = [one[0] for one in ask.description]
        rows = []
        for row in ask:
            said = {}
            for column, value in zip(columns, row):
                if column in out or value is None or column == f"{table[3:]}_id":
                    continue
                if column in KEYS:
                    column, value = column[:-3], names[column][value]
                said[column] = round(value, 6) if isinstance(value, float) else value
            rows.append(said)
        if rows:
            result[table] = sorted(rows, key=lambda row: [str(value) for value in row.values()])
    return result
