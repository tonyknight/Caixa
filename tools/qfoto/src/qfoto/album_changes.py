"""Making and changing smart albums, albums and folders. Each change is at once in the database, in
`albums.yaml` and in the gallery.

A smart album, album or folder is named by its kind and its number, such as `("smart", 3)`.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterable, Iterator, Optional

from qfoto import albums, index
from qfoto.errors import QfotoError
from qfoto.library import Library
from qfoto.words import fold

One = tuple[str, int]
Place = tuple[Optional[int], int]
TABLES = {
    "smart": ("cx_smart_album", "smart_album_id"),
    "album": ("cx_album", "album_id"),
    "folder": ("cx_album", "album_id"),
}
CALLED = {"smart": "smart album", "album": "album", "folder": "folder"}


def make(
    library: Library,
    kind: str,
    name: str,
    *,
    query: str = "",
    photos: Iterable[int] = (),
    folder: int | None = None,
    about: str | None = None,
) -> One:
    """Make a smart album, an album or a folder, after the others in its folder."""
    if kind not in TABLES:
        raise QfotoError(f"There is no such kind of album: {kind}.")
    with _changing(library) as database:
        _folder(database, folder)
        name = _name(database, name, folder)
        place = len(albums.names_in(database, folder))
        made = albums.moment(database)
        if kind == "smart":
            query = _query(query)
            id = albums.insert_smart(database, folder, name, query, place, made, about or None)
        else:
            id = albums.insert(database, folder, kind, name, place, made, about or None)
        if kind == "album":
            _put_in(database, id, photos)
    return kind, id


def change(
    library: Library,
    one: One,
    *,
    name: str | None = None,
    about: str | None = None,
    query: str | None = None,
    to: Place | None = None,
) -> None:
    """Change what is given, all of it or, when a part cannot be done, nothing. An empty `about` takes
    it away. `to`: the folder it goes to, None for the top level, and its place there, from 0."""
    table, key = TABLES.get(one[0], ("", ""))
    with _changing(library) as database:
        before = _where(database, one)
        folder = to[0] if to else before
        _outside(database, one, folder)
        said: dict[str, str | int | None] = {"parent_album_id": folder}
        if name is not None or folder != before:
            name = _called(database, one) if name is None else name
            said["album_name"] = _name(database, name, folder, one)
        if about is not None:
            said["description"] = about.strip() or None
        if query is not None and one[0] == "smart":
            said["query"] = _query(query)
        for column, value in said.items():
            database.execute(f"UPDATE {table} SET {column} = ? WHERE {key} = ?", (value, one[1]))
        if to:
            there = [other for other in _in_order(database, folder) if other != one]
            there.insert(max(0, to[1]), one)
            _number(database, there)


def move(library: Library, one: One, folder: int | None, place: int) -> None:
    """Move it into a folder, or None for the top level, to be the one at `place` there, from 0."""
    change(library, one, to=(folder, place))


def remove(library: Library, one: One) -> None:
    """Remove it. The photos of an album stay, and what a folder held moves to the top level."""
    with _changing(library) as database:
        _where(database, one)
        table, key = TABLES[one[0]]
        held = _in_order(database, one[1]) if one[0] == "folder" else []
        for other in held:
            name = albums.free_name(database, _called(database, other), None)
            its, number = TABLES[other[0]]
            database.execute(
                f"UPDATE {its} SET album_name = ?, parent_album_id = NULL WHERE {number} = ?",
                (name, other[1]),
            )
        database.execute(f"DELETE FROM {table} WHERE {key} = ?", (one[1],))
        if held:
            rest = [other for other in _in_order(database, None) if other not in held]
            _number(database, rest + held)


def put_in(library: Library, album: int, photos: Iterable[int]) -> int:
    """Put photos in an album, and say how many were not in it yet."""
    with _changing(library) as database:
        _where(database, ("album", album))
        return _put_in(database, album, photos)


def take_out(library: Library, album: int, photos: Iterable[int]) -> int:
    """Take photos out of an album, and say how many were in it. The photos themselves stay."""
    with _changing(library) as database:
        _where(database, ("album", album))
        before = database.total_changes
        database.executemany(
            "DELETE FROM cx_album_photo WHERE album_id = ? AND photo_id = ?",
            [(album, photo) for photo in photos],
        )
        return database.total_changes - before


@contextmanager
def _changing(library: Library) -> Iterator[sqlite3.Connection]:
    with library.database:
        yield library.database
    albums.save(library)
    index.write(library, ())


def _where(database: sqlite3.Connection, one: One) -> int | None:
    """The folder it is in. It is an error when it is not there: it may be gone meanwhile."""
    kind, id = one
    table, key = TABLES.get(kind, ("cx_album", "album_id"))
    more = "" if kind == "smart" else " AND album_kind = :kind"
    row = database.execute(
        f"SELECT parent_album_id FROM {table} WHERE {key} = :id{more}", {"id": id, "kind": kind}
    ).fetchone()
    if row is None:
        raise QfotoError(f"This {CALLED.get(kind, 'album')} is not there any more.")
    folder: int | None = row[0]
    return folder


def _folder(database: sqlite3.Connection, folder: int | None) -> None:
    if folder is not None:
        _where(database, ("folder", folder))


def _outside(database: sqlite3.Connection, one: One, folder: int | None) -> None:
    """The folder must be there, and be neither this one nor in it."""
    while folder is not None:
        if one == ("folder", folder):
            raise QfotoError("A folder cannot be moved into itself.")
        folder = _where(database, ("folder", folder))


def _called(database: sqlite3.Connection, one: One) -> str:
    table, key = TABLES[one[0]]
    ask = f"SELECT album_name FROM {table} WHERE {key} = ?"
    return str(database.execute(ask, (one[1],)).fetchone()[0])


def _name(
    database: sqlite3.Connection, name: str, folder: int | None, own: One | None = None
) -> str:
    name = " ".join(name.split())
    if not name:
        raise QfotoError("It needs a name.")
    there = albums.names_in(database, folder).get(fold(name))
    if there and there != own:
        raise QfotoError(
            f"There is already {_a(there[0])} called “{_called(database, there)}” here."
        )
    return name


def _a(kind: str) -> str:
    return f"an {CALLED[kind]}" if kind == "album" else f"a {CALLED[kind]}"


def _query(query: str) -> str:
    query = query.strip()
    if not query:
        raise QfotoError('A smart album needs a query, such as: person:"Ana Silva" date:2019')
    return query


def _in_order(database: sqlite3.Connection, folder: int | None) -> list[One]:
    return [
        (kind, id)
        for kind, id, *_ in database.execute(
            "SELECT album_kind, album_id, sort_order AS place, created_at AS made FROM cx_album"
            " WHERE parent_album_id IS :folder"
            " UNION ALL SELECT 'smart', smart_album_id, sort_order, created_at FROM cx_smart_album"
            " WHERE parent_album_id IS :folder ORDER BY place, made",
            {"folder": folder},
        )
    ]


def _number(database: sqlite3.Connection, entries: list[One]) -> None:
    for place, (kind, id) in enumerate(entries):
        table, key = TABLES[kind]
        database.execute(f"UPDATE {table} SET sort_order = ? WHERE {key} = ?", (place, id))


def _put_in(database: sqlite3.Connection, album: int, photos: Iterable[int]) -> int:
    try:
        return albums.put_in(database, album, list(photos))
    except sqlite3.IntegrityError as error:
        raise QfotoError("One of these photos is not in the library any more.") from error
