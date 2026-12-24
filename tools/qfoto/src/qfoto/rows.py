"""A photo's rows in the database."""

from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from qfoto.dates import Date


def modified_at(stat: os.stat_result) -> str:
    """When a file was last changed, exactly, as the database writes it."""
    seconds, rest = divmod(stat.st_mtime_ns, 1_000_000_000)
    whole = datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    return f"{whole}.{rest:09}".rstrip("0").rstrip(".") + "Z"


def add_photo(
    database: sqlite3.Connection,
    root: Path,
    path: str,
    media: str,
    sha256: str,
    original: str,
    converted_from: str | None,
    import_id: int | None,
    now: str,
) -> int:
    """A new photo's row, and its state: nothing read, nothing drawn yet."""
    stat = os.stat(root / path)
    name = path.rsplit("/", 1)[-1]
    added = database.execute(
        "INSERT INTO cx_photo (file_path, file_name, file_type, media_kind, file_size_bytes,"
        " file_modified_at, file_sha256, original_sha256, converted_from, import_id, added_at,"
        " last_seen_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            *(path, name, os.path.splitext(name)[1].lower().lstrip("."), media, stat.st_size),
            *(modified_at(stat), sha256, original, converted_from, import_id, now, now),
        ),
    )
    photo_id = added.lastrowid
    assert photo_id is not None
    database.execute("INSERT INTO cx_photo_status (photo_id) VALUES (?)", (photo_id,))
    return photo_id


def set_file(
    database: sqlite3.Connection, root: Path, photo_id: int, path: str, sha256: str, now: str
) -> None:
    """Where a photo's file is now, and what it holds. Its original fingerprint stays."""
    stat = os.stat(root / path)
    name = path.rsplit("/", 1)[-1]
    database.execute(
        "UPDATE cx_photo SET file_path = ?, file_name = ?, file_type = ?, file_size_bytes = ?,"
        " file_modified_at = ?, file_sha256 = ?, original_sha256 = coalesce(original_sha256, ?),"
        " last_seen_at = ?, missing_since = NULL WHERE photo_id = ?",
        (
            *(path, name, os.path.splitext(name)[1].lower().lstrip("."), stat.st_size),
            *(modified_at(stat), sha256, sha256, now, photo_id),
        ),
    )


def set_date(database: sqlite3.Connection, photo_id: int, date: Date | None) -> None:
    database.execute(
        "UPDATE cx_photo SET cx_date_taken = ?, cx_date_taken_precision = ?,"
        " cx_date_taken_utc_offset = ? WHERE photo_id = ?",
        (
            date and date.text,
            date and date.precision,
            date.offset if date and date.hour is not None else None,
            photo_id,
        ),
    )


def new_import(database: sqlite3.Connection, how: str, note: str | None, now: str) -> int:
    """A batch of photos added to the library."""
    added = database.execute(
        "INSERT INTO cx_import (import_uuid, started_at, how, note) VALUES (?, ?, ?, ?)",
        (str(uuid.uuid4()), now, how, note),
    )
    assert added.lastrowid is not None
    return added.lastrowid
