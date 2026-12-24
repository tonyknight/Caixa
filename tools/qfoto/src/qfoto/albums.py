"""Smart albums, albums and the folders they are in, and `.qfoto/albums.yaml` (D8).

People make these; nothing in the photos could bring them back. So each change is also written to
the file, and a database that is made again reads it. A person can read it too: each album lists its
photos, each by the first characters of its original fingerprint, which never changes, and its path.
A photo that cannot be found stays in the file, and is in its album again when it is back.
"""

from __future__ import annotations

import re
import sqlite3
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Collection, Iterator

import yaml

from qfoto.database import now
from qfoto.errors import QfotoError
from qfoto.files import write_text
from qfoto.library import Library
from qfoto.words import fold

FILE = "albums.yaml"
KINDS = {"smart": "smart album", "album": "album", "folder": "folder"}
WAITING = "not found"
MARK = 16  # characters of the original fingerprint, as in the gallery's links
LINE = re.compile(rf"([0-9a-f]{{{MARK}}}) (.+)", re.DOTALL)
PLAIN = re.compile(r"[0-9a-f]{16} [\w/][\w/ .,()\[\]+&'!=@~-]*(?<! )")  # needs no quotes in YAML
READER: Any = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

HEAD = """\
# The smart albums and albums of this photo library, written by qfoto after each change.
# A smart album finds its photos by its query. An album lists them, each by the first characters
# of its original fingerprint and its path.
# This file is read when the database is made again, with: qfoto rebuild
"""


@dataclass
class Entry:
    """A smart album, an album, or a folder that holds them."""

    kind: str  # "smart", "album" or "folder"
    id: int
    name: str
    about: str | None = None
    created: str = ""
    query: str = ""  # of a smart album
    photos: list[int] = field(default_factory=list)  # of an album, in its order
    holds: list[Entry] = field(default_factory=list)  # of a folder


@dataclass
class _Written:
    """The same, as the file has it."""

    kind: str
    name: str
    about: str | None
    created: str
    query: str
    photos: list[str]
    waiting: list[str]
    holds: list[_Written]


def read(database: sqlite3.Connection) -> list[Entry]:
    """All there are: those of the top level, in their order, each folder with what it holds."""
    inside: dict[int | None, list[tuple[int, str, Entry]]] = defaultdict(list)
    photos: dict[int, list[int]] = defaultdict(list)
    for album, photo in database.execute(
        "SELECT album_id, photo_id FROM cx_album_photo ORDER BY album_id, sort_order, photo_id"
    ):
        photos[album].append(photo)
    for id, parent, kind, name, order, created, about in database.execute(
        "SELECT album_id, parent_album_id, album_kind, album_name, sort_order, created_at,"
        " description FROM cx_album"
    ):
        entry = Entry(kind, id, name, about, created, photos=photos[id])
        inside[parent].append((order, created, entry))
    for id, parent, name, query, order, created, about in database.execute(
        "SELECT smart_album_id, parent_album_id, album_name, query, sort_order, created_at,"
        " description FROM cx_smart_album"
    ):
        inside[parent].append((order, created, Entry("smart", id, name, about, created, query)))

    def of(parent: int | None) -> list[Entry]:
        entries = [entry for *_, entry in sorted(inside[parent], key=lambda one: one[:2])]
        for entry in entries:
            if entry.kind == "folder":
                entry.holds = of(entry.id)
        return entries

    return of(None)


def everyone(entries: list[Any]) -> Iterator[Any]:
    """Each entry, and after a folder what it holds."""
    for entry in entries:
        yield entry
        yield from everyone(entry.holds)


def moment(database: sqlite3.Connection) -> str:
    """Now; a little later when something was made just now, so that each has a time of its own."""
    while True:
        said = now()
        if not database.execute(
            "SELECT 1 FROM cx_album WHERE created_at = :said"
            " UNION ALL SELECT 1 FROM cx_smart_album WHERE created_at = :said",
            {"said": said},
        ).fetchone():
            return said
        time.sleep(0.001)


def free_name(database: sqlite3.Connection, name: str, folder: int | None) -> str:
    """The name, or `name 2` when there is one of that name in the folder already."""
    taken = names_in(database, folder)
    number = 2
    free = name
    while fold(free) in taken:
        free = f"{name} {number}"
        number += 1
    return free


def names_in(database: sqlite3.Connection, folder: int | None) -> dict[str, tuple[str, int]]:
    """The names in a folder, as they are compared, and what has each."""
    found = {}
    for kind, id, name in database.execute(
        "SELECT album_kind, album_id, album_name FROM cx_album WHERE parent_album_id IS :folder"
        " UNION ALL SELECT 'smart', smart_album_id, album_name FROM cx_smart_album"
        " WHERE parent_album_id IS :folder",
        {"folder": folder},
    ):
        found[fold(name)] = (kind, id)
    return found


# --- the file ---


def save(library: Library, waiting: dict[str, list[str]] | None = None) -> None:
    """Write the file. `waiting`: the photos not found, by when their album was made; None keeps
    those the file has."""
    path = library.folder / FILE
    if waiting is None:
        waiting = _waiting(path)
    entries = read(library.database)
    if not entries and not path.exists():
        return
    photos = {
        photo_id: f"{mark[:MARK]} {file}" if mark else file
        for photo_id, mark, file in library.database.execute(
            "SELECT photo_id, original_sha256, file_path FROM cx_photo"
            " WHERE photo_id IN (SELECT photo_id FROM cx_album_photo)"
        )
    }
    lines = [HEAD]
    for entry in entries:
        lines += _lines(entry, "", photos, waiting)
    write_text(path, "\n".join(lines) + "\n")


def _lines(
    entry: Entry, before: str, photos: dict[int, str], waiting: dict[str, list[str]]
) -> list[str]:
    within = before + "  "
    lines = [f"{before}- {KINDS[entry.kind]}: {_scalar(entry.name)}"]
    if entry.kind == "smart":
        lines.append(f"{within}query: {_scalar(entry.query)}")
    if entry.about:
        lines.append(f"{within}about: {_scalar(entry.about)}")
    lines.append(f"{within}created: {_scalar(entry.created)}")
    for title, those in (
        ("photos", [photos[photo] for photo in entry.photos]),
        (WAITING, waiting.get(entry.created, []) if entry.kind == "album" else []),
    ):
        if those:
            lines.append(f"{within}{title}:")
            lines += [f"{within}- {_scalar(photo)}" for photo in those]
    if entry.holds:
        lines.append(f"{within}holds:")
        for one in entry.holds:
            lines += _lines(one, within, photos, waiting)
    if not before:
        lines.append("")
    return lines


def _scalar(text: str) -> str:
    if PLAIN.fullmatch(text):
        return text  # (there may be very many of these)
    said = str(yaml.safe_dump(text, allow_unicode=True, width=float("inf")))
    return said.removesuffix("\n...\n").rstrip("\n")


def load(library: Library) -> list[_Written]:
    """What the file says. One that cannot be read is an error: a rebuild must not lose it."""
    path = library.folder / FILE
    try:
        raw = yaml.load(path.read_text("utf-8"), READER)
    except FileNotFoundError:
        return []
    except (yaml.YAMLError, UnicodeDecodeError) as error:
        raise QfotoError(f"{path} cannot be read: {error}") from error
    return _entries(path, raw)


def _entries(path: Path, raw: Any) -> list[_Written]:
    def strange(what: object) -> QfotoError:
        return QfotoError(
            f"{path} should list smart albums, albums and folders. This is none: {what!r}"
        )

    entries = []
    if not isinstance(raw or [], list):
        raise strange(raw)
    for one in raw or []:
        kinds = [kind for kind, word in KINDS.items() if isinstance(one, dict) and word in one]
        if len(kinds) != 1:
            raise strange(one)
        [kind] = kinds
        name, query = (str(one.get(key) or "").strip() for key in (KINDS[kind], "query"))
        if not name or (kind == "smart" and not query):
            raise strange(one)
        photos, waiting = (one.get(key) or [] for key in ("photos", WAITING))
        if not isinstance(photos, list) or not isinstance(waiting, list):
            raise strange(one)
        entries.append(
            _Written(
                kind,
                name,
                str(one["about"]) if one.get("about") else None,
                str(one.get("created") or ""),
                query,
                [str(photo) for photo in photos],
                [str(photo) for photo in waiting],
                _entries(path, one.get("holds")) if kind == "folder" else [],
            )
        )
    return entries


def _waiting(path: Path) -> dict[str, list[str]]:
    """The photos the file has that were not found, by when their album was made."""
    try:
        text = path.read_text("utf-8")
    except FileNotFoundError:
        return {}
    if not re.search(f"^ +{WAITING}:", text, re.MULTILINE):
        return {}  # (nearly always; reading a very long file as YAML takes a while)
    try:
        written = _entries(path, yaml.load(text, READER))
    except (yaml.YAMLError, QfotoError):
        return {}  # someone changed it, and it is about to be written again
    return {one.created: one.waiting for one in everyone(written) if one.waiting}


# --- back into the database ---


def restore(library: Library, written: list[_Written]) -> int:
    """Put into a new database what the file said, and say how many photos were not found."""
    if not written:
        return 0
    database = library.database
    find = _Finder(database)
    waiting: dict[str, list[str]] = {}
    times: set[str] = set()

    def put(entries: list[_Written], folder: int | None) -> None:
        for place, one in enumerate(entries):
            created = one.created if one.created and one.created not in times else moment(database)
            times.add(created)
            name = free_name(database, one.name, folder)
            if one.kind == "smart":
                insert_smart(database, folder, name, one.query, place, created, one.about)
                continue
            id = insert(database, folder, one.kind, name, place, created, one.about)
            found, lost = find.all(one.photos + one.waiting)
            put_in(database, id, found)
            if lost:
                waiting[created] = lost
            put(one.holds, id)

    with database:
        put(written, None)
    save(library, waiting)
    return sum(map(len, waiting.values()))


def follow(library: Library, changed: Collection[int]) -> None:
    """After photos were added, changed or moved: those an album was waiting for join it, and the
    file names the others as they are now."""
    path = library.folder / FILE
    waiting = _waiting(path)
    database = library.database
    joined = 0
    if waiting:
        find = _Finder(database)
        with database:
            for created, photos in list(waiting.items()):
                album = database.execute(
                    "SELECT album_id FROM cx_album WHERE created_at = ?", (created,)
                ).fetchone()
                found, lost = find.all(photos)
                if album and found:
                    joined += put_in(database, album[0], found)
                    waiting[created] = lost
    members = {id for (id,) in database.execute("SELECT photo_id FROM cx_album_photo")}
    if joined or not members.isdisjoint(changed):
        save(library, waiting)


class _Finder:
    """Finds the photo a line of the file means: the one with that fingerprint, and of several the
    one with that path; else the one with that path, for a photo that was edited."""

    def __init__(self, database: sqlite3.Connection) -> None:
        self.by_path: dict[str, int] = {}
        self.by_mark: dict[str, int] = {}
        self.by_both: dict[str, int] = {}
        for id, mark, path in database.execute(
            f"SELECT photo_id, substr(original_sha256, 1, {MARK}), file_path FROM cx_photo"
            " ORDER BY photo_id"
        ):
            self.by_path[path] = id
            self.by_mark.setdefault(mark, id)
            self.by_both[f"{mark} {path}"] = id

    def one(self, line: str) -> int | None:
        if line in self.by_both:
            return self.by_both[line]
        parted = LINE.fullmatch(line)
        mark, path = parted.groups() if parted else ("", line)
        return self.by_mark.get(mark, self.by_path.get(path))

    def all(self, lines: list[str]) -> tuple[list[int], list[str]]:
        """The photos found, and the lines of those that were not."""
        found = [(line, self.one(line)) for line in lines]
        return [id for _, id in found if id is not None], [line for line, id in found if id is None]


# --- rows ---


def insert(
    database: sqlite3.Connection,
    folder: int | None,
    kind: str,
    name: str,
    place: int,
    created: str,
    about: str | None,
) -> int:
    made = database.execute(
        "INSERT INTO cx_album (parent_album_id, album_kind, album_name, sort_order, created_at,"
        " description) VALUES (?, ?, ?, ?, ?, ?)",
        (folder, kind, name, place, created, about),
    )
    assert made.lastrowid is not None
    return made.lastrowid


def insert_smart(
    database: sqlite3.Connection,
    folder: int | None,
    name: str,
    query: str,
    place: int,
    created: str,
    about: str | None,
) -> int:
    made = database.execute(
        "INSERT INTO cx_smart_album (parent_album_id, album_name, query, sort_order, created_at,"
        " description) VALUES (?, ?, ?, ?, ?, ?)",
        (folder, name, query, place, created, about),
    )
    assert made.lastrowid is not None
    return made.lastrowid


def put_in(database: sqlite3.Connection, album: int, photos: list[int]) -> int:
    """Put photos in an album, after those it has; how many were new to it."""
    [last] = database.execute(
        "SELECT coalesce(max(sort_order) + 1, 0) FROM cx_album_photo WHERE album_id = ?", (album,)
    ).fetchone()
    before = database.total_changes
    database.executemany(
        "INSERT OR IGNORE INTO cx_album_photo VALUES (?, ?, ?, ?)",
        [(album, photo, last + k, now()) for k, photo in enumerate(photos)],
    )
    return database.total_changes - before
