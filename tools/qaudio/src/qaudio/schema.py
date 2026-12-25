"""The vault database's tables (`data/schema/`, word for word the Schema's) and their versions.

A new vault runs every version in turn; an older one runs those it lacks. Each version is one
transaction: a migration that fails leaves the vault as it was.
"""

from __future__ import annotations

import sqlite3
from importlib import resources

from qaudio.errors import QaudioError

VERSION = 1
OLDEST_SQLITE = (3, 37, 0)  # STRICT tables


def check_sqlite(version: tuple[int, ...] = sqlite3.sqlite_version_info) -> None:
    """Refuse a Python whose SQLite cannot hold the tables."""
    if version < OLDEST_SQLITE:
        have = ".".join(map(str, version))
        raise QaudioError(
            f"This Python's SQLite is {have}, and a qaudio vault needs 3.37 or newer. "
            "A newer Python brings a newer SQLite."
        )


def sql(version: int) -> str:
    """The statements that make a version from the one before it."""
    return (resources.files("qaudio") / "data" / "schema" / f"{version}.sql").read_text("utf-8")


def version_of(database: sqlite3.Connection) -> int:
    return int(database.execute("PRAGMA user_version").fetchone()[0])


def migrate(database: sqlite3.Connection, up_to: int = VERSION) -> list[int]:
    """Bring the tables to `up_to`, and say which versions were run."""
    check_sqlite()
    have = version_of(database)
    if have > VERSION:
        raise QaudioError(
            f"This vault was made by a newer qaudio (its version is {have}; this qaudio knows up to "
            f"{VERSION}). Nothing was changed. Please update qaudio."
        )
    ran = []
    for version in range(have + 1, up_to + 1):
        stamp = f"UPDATE cx_vault SET schema_version = {version};"
        try:
            database.executescript(f"BEGIN IMMEDIATE;\n{sql(version)}\n{stamp}\nCOMMIT;")
        except sqlite3.Error:
            if database.in_transaction:
                database.rollback()
            raise
        ran.append(version)
    return ran
