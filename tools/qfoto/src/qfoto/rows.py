"""A photo's rows in the database."""

from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from qfoto import dates
from qfoto.dates import Date
from qfoto.metadata import VERSION, Reading, sources
from qfoto.nested import SEPARATOR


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


def set_reading(database: sqlite3.Connection, photo_id: int, said: Reading, now: str) -> None:
    """Everything a photo says about itself, in place of what was read from it before."""
    columns = [name for name, how in sources()["columns"].items() if how["type"] != "generated"]
    database.execute(
        f"UPDATE cx_photo SET {', '.join(f'{name} = ?' for name in columns)} WHERE photo_id = ?",
        (*(said.values.get(name) for name in columns), photo_id),
    )
    database.execute(
        "UPDATE cx_photo SET live_photo_mark = ?, video_seconds = ? WHERE photo_id = ?",
        (said.live_photo_mark, said.seconds, photo_id),
    )
    if said.original:  # only where the row has none of its own yet
        database.execute(
            "UPDATE cx_photo SET original_sha256 = ? WHERE photo_id = ?"
            " AND (original_sha256 IS NULL OR original_sha256 = file_sha256)",
            (said.original, photo_id),
        )
    for table in READ_TABLES:
        database.execute(f"DELETE FROM {table} WHERE photo_id = ?", (photo_id,))
    database.executemany(
        "INSERT INTO cx_value_source VALUES (?, ?, ?, ?)",
        [(photo_id, name, one.tag, int(one.sidecar)) for name, one in said.sources.items()],
    )
    database.executemany(
        "INSERT INTO cx_value_conflict VALUES (?, ?, ?, ?, ?)",
        [(photo_id, name, one.tag, int(one.sidecar), lost) for name, one, lost in said.conflicts],
    )
    for keyword in said.keywords:
        keyword_id = _named(database, "cx_keyword", "keyword_id", "keyword", keyword)
        database.execute("INSERT INTO cx_photo_keyword VALUES (?, ?)", (photo_id, keyword_id))
    for tag in said.tags:
        database.execute(
            "INSERT OR IGNORE INTO cx_photo_tag VALUES (?, ?, ?, ?)",
            (photo_id, _tag(database, tag.levels), tag.scheme, tag.as_written),
        )
    for name, where in said.people:
        person_id = _named(database, "cx_person", "person_id", "person_name", name)
        database.execute(
            "INSERT INTO cx_photo_person VALUES (?, ?, ?)", (photo_id, person_id, where)
        )
    for region in said.regions:
        person = None
        if region.name and region.kind == "face":
            person = _named(database, "cx_person", "person_id", "person_name", region.name)
        database.execute(
            "INSERT INTO cx_face_region (photo_id, person_id, region_type, name_as_written, left_edge,"
            " top_edge, width, height, image_width, image_height, region_scheme)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                *(photo_id, person, region.kind, region.name, region.left, region.top),
                *(region.width, region.height, *(region.applied or (None, None)), region.scheme),
            ),
        )
    database.execute(
        "UPDATE cx_photo_status SET metadata_status = ?, metadata_reader_version = ?,"
        " metadata_read_at = ?, metadata_error = ?, live_photo_read = 1 WHERE photo_id = ?",
        ("error" if said.unreadable else "ok", VERSION, now, said.error, photo_id),
    )


READ_TABLES = (
    *("cx_value_source", "cx_value_conflict", "cx_photo_keyword", "cx_photo_tag"),
    *("cx_photo_person", "cx_face_region"),
)


def _named(database: sqlite3.Connection, table: str, key: str, column: str, value: str) -> int:
    """The row of a keyword or a person, made when it is new."""
    ask = f"SELECT {key} FROM {table} WHERE {column} = ?"
    found = database.execute(ask, (value,)).fetchone()
    if found is not None:
        return int(found[0])
    added = database.execute(f"INSERT INTO {table} ({column}) VALUES (?)", (value,)).lastrowid
    assert added is not None
    return added


def _tag(database: sqlite3.Connection, levels: tuple[str, ...]) -> int:
    """The deepest of a nested tag's rows; each level above it is made too."""
    tag_id: int | None = None
    for depth in range(1, len(levels) + 1):
        path = SEPARATOR.join(levels[:depth])
        found = database.execute("SELECT tag_id FROM cx_tag WHERE tag_path = ?", (path,)).fetchone()
        if found is None:
            tag_id = database.execute(
                "INSERT INTO cx_tag (parent_tag_id, tag_name, tag_path) VALUES (?, ?, ?)",
                (tag_id, levels[depth - 1], path),
            ).lastrowid
        else:
            tag_id = int(found[0])
    assert tag_id is not None
    return tag_id


def set_sidecars(
    database: sqlite3.Connection, root: Path, photo_id: int, held: Sequence[tuple[str, str]]
) -> None:
    """The sidecars read with a photo: where each is, and its hash. One read with two photos, as
    `IMG_1.xmp` with `IMG_1.JPG` and `IMG_1.MOV`, is noted once."""
    database.execute("DELETE FROM cx_sidecar WHERE photo_id = ?", (photo_id,))
    for path, sha256 in held:
        stat = os.stat(root / path)
        database.execute(
            "INSERT OR IGNORE INTO cx_sidecar (photo_id, file_path, file_size_bytes, file_modified_at,"
            " file_sha256) VALUES (?, ?, ?, ?, ?)",
            (photo_id, path, stat.st_size, modified_at(stat), sha256),
        )


def set_thumbnails(
    database: sqlite3.Connection,
    photo_id: int,
    version: int,
    now: str,
    error: str | None = None,
    override: str | None = None,
) -> None:
    """A photo's thumbnails are made, or could not be; `override` is their name when the photo's own
    was too long."""
    database.execute(
        "UPDATE cx_photo_status SET thumbnail_status = ?, thumbnail_spec_version = ?,"
        " thumbnail_made_at = ?, thumbnail_error = ?, thumbnail_path_override = ? WHERE photo_id = ?",
        ("error" if error else "ok", version, now, error, override, photo_id),
    )


def draw_again(database: sqlite3.Connection, photo_id: int) -> None:
    """A photo's picture has changed: its thumbnails are to be made again."""
    database.execute(
        "UPDATE cx_photo_status SET thumbnail_status = 'pending', thumbnail_error = NULL"
        " WHERE photo_id = ?",
        (photo_id,),
    )


def set_size(database: sqlite3.Connection, photo_id: int, size: tuple[int, int]) -> None:
    """The size of the picture as it is seen, from what opened it."""
    database.execute(
        "UPDATE cx_photo SET cx_width = ?, cx_height = ? WHERE photo_id = ? AND cx_width IS NOT NULL",
        (*size, photo_id),
    )


def move_file(database: sqlite3.Connection, photo_id: int, path: str, now: str) -> None:
    """A photo's file has another place or name, and nothing else is new."""
    name = path.rsplit("/", 1)[-1]
    database.execute(
        "UPDATE cx_photo SET file_path = ?, file_name = ?, file_type = ?, last_seen_at = ?"
        " WHERE photo_id = ?",
        (path, name, os.path.splitext(name)[1].lower().lstrip("."), now, photo_id),
    )


def date_of(database: sqlite3.Connection, photo_id: int) -> Date | None:
    """When a photo was taken, from its row."""
    [(text, offset)] = database.execute(
        "SELECT cx_date_taken, cx_date_taken_utc_offset FROM cx_photo WHERE photo_id = ?",
        (photo_id,),
    )
    return dates.parse(f"{text}{offset or ''}") if text else None


def sweep(database: sqlite3.Connection) -> None:
    """Remove keywords, tags and people that no photo has any more."""
    database.execute(
        "DELETE FROM cx_keyword WHERE keyword_id NOT IN (SELECT keyword_id FROM cx_photo_keyword)"
    )
    database.execute(
        "DELETE FROM cx_person WHERE person_id NOT IN (SELECT person_id FROM cx_photo_person)"
        " AND person_id NOT IN"
        " (SELECT person_id FROM cx_face_region WHERE person_id IS NOT NULL)"
    )
    while database.execute(  # a tag with nothing beneath it; then perhaps the one above it
        "DELETE FROM cx_tag WHERE tag_id NOT IN (SELECT tag_id FROM cx_photo_tag) AND tag_id NOT IN"
        " (SELECT parent_tag_id FROM cx_tag WHERE parent_tag_id IS NOT NULL)"
    ).rowcount:
        pass


def new_import(database: sqlite3.Connection, how: str, note: str | None, now: str) -> int:
    """A batch of photos added to the library."""
    added = database.execute(
        "INSERT INTO cx_import (import_uuid, started_at, how, note) VALUES (?, ?, ?, ?)",
        (str(uuid.uuid4()), now, how, note),
    )
    assert added.lastrowid is not None
    return added.lastrowid
