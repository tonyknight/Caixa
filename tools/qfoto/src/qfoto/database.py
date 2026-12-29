"""Opening the library's database, and leaving it as one ordinary file (D7)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from qfoto import schema


def now() -> str:
    """This moment as the database writes it."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def open_to_work(path: Path) -> sqlite3.Connection:
    """Open the database to change it, bringing an older one up to date."""
    schema.check_sqlite()
    database = sqlite3.connect(path, check_same_thread=False)
    try:
        database.execute("PRAGMA foreign_keys = ON")
        database.execute("PRAGMA journal_mode = WAL")
        database.execute("PRAGMA synchronous = NORMAL")
        schema.migrate(database)
    except BaseException:
        database.close()
        raise
    return database


def open_to_look(path: Path) -> sqlite3.Connection:
    """Open the database to read it, wherever it is, a read-only disk too. An older one is read as what
    it will be once it is worked on: a copy in memory is brought up to date, and the file stays as it is.
    """
    address = f"file:{quote(str(path))}?mode=ro"
    database = sqlite3.connect(address, uri=True, check_same_thread=False)
    try:
        database.execute("SELECT count(*) FROM sqlite_master")
    except sqlite3.OperationalError:  # left in write-ahead mode by a crash, on a read-only disk
        database.close()
        database = sqlite3.connect(address + "&immutable=1", uri=True, check_same_thread=False)
    if 0 < schema.version_of(database) < schema.VERSION:
        older, database = database, sqlite3.connect(":memory:", check_same_thread=False)
        older.backup(database)
        older.close()
        schema.migrate(database)
    return database


def close(database: sqlite3.Connection) -> None:
    """Fold SQLite's side files back in, leaving one file any SQLite program can open."""
    try:
        database.rollback()
        database.execute("PRAGMA optimize")
        database.execute("PRAGMA journal_mode = DELETE")
    except sqlite3.OperationalError:
        pass  # someone is reading it: SQLite folds them in when the last reader is done
    finally:
        database.close()
