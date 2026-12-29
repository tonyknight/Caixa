"""Videos that go to another program: what is known of each, and letting them go (Rules, section 8).

The other program moves the files. Only when one is not here any more is it forgotten here, so that it is
known in one of the two places at every moment. What was let go is written to `.qfoto/data/given.json`:
an undo of an earlier import must not bring its rows back.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from qfoto import albums, config, faces, index, live, rows, thumbnails
from qfoto.files import write_text
from qfoto.library import Library

FILE = "given.json"
OURS = f"media_kind = 'video' AND {live.THERE} AND NOT {live.CLIP}"  # those that are no clip
# (a scan may have marked one missing in between)
ALL = f"SELECT photo_id, file_path, original_sha256 FROM cx_photo WHERE media_kind = 'video' AND NOT {live.CLIP}"
SOME = 500  # rows at a time


@dataclass(frozen=True)
class Film:
    """A video, and all that is known of it."""

    path: str
    fingerprint: str  # of the file as it is now: 64 characters
    original: str  # its original one, which never changes
    bytes: int
    taken: str | None  # 2023-07-04T18:30:05, or as much of it as is known
    offset: str | None  # from UTC, as +01:00
    people: tuple[str, ...]
    keywords: tuple[str, ...]
    tags: tuple[str, ...]  # nested ones, such as People|Family|Ana Silva
    caption: str | None
    place: str  # such as Praça do Comércio, Lisbon, Portugal; "" where nothing is said
    position: tuple[float, float, float | None] | None  # latitude, longitude, and height in metres
    beside: tuple[str, ...]  # its sidecars


@dataclass(frozen=True)
class Album:
    """An album that has videos."""

    name: str
    folders: tuple[str, ...]  # those it is in, the outermost first
    about: str | None
    films: tuple[str, ...]  # the paths of its videos, in its order
    photos: int  # how many it has beside them


@dataclass(frozen=True)
class Videos:
    films: tuple[Film, ...]  # by when they were taken, those without a date last
    albums: tuple[Album, ...]


def videos(library: Library) -> Videos:
    """What the library knows of its videos, but for the clips of Live Photos."""
    database = library.database
    within = f"photo_id IN (SELECT photo_id FROM cx_photo WHERE {OURS})"
    people = _many(database, f"{index.PEOPLE} {within}")
    keywords = _many(database, f"{index.KEYWORDS} {within}")
    tags = _many(database, f"{index.TAGS} {within}")
    beside = _many(database, f"{index.SIDECARS} {within}")
    films: dict[int, Film] = {}
    for number, path, held, original, size, taken, offset, caption, *place, east, north, height in database.execute(
        "SELECT photo_id, file_path, file_sha256, original_sha256, file_size_bytes, cx_date_taken,"
        " cx_date_taken_utc_offset, cx_caption, cx_sublocation, cx_city, cx_state_province, cx_country,"
        f" cx_longitude, cx_latitude, cx_altitude_meters FROM cx_photo WHERE {OURS}"
        " ORDER BY cx_date_taken IS NULL, cx_date_taken, file_path"
    ):  # fmt: skip
        films[number] = Film(
            *(path, held, original, size, taken, offset),
            *(people[number], keywords[number], tags[number], caption),
            place=", ".join(dict.fromkeys(one for one in place if one)),
            position=None if north is None else (north, east, height),
            beside=beside[number],
        )
    return Videos(tuple(films.values()), tuple(_albums(library, films)))


def _many(database: sqlite3.Connection, ask: str) -> dict[int, tuple[str, ...]]:
    found: dict[int, tuple[str, ...]] = defaultdict(tuple)
    for number, value in database.execute(f"{ask} ORDER BY 1, 2"):
        found[number] += (value,)
    return found


def _albums(library: Library, films: dict[int, Film]) -> Iterable[Album]:
    def of(entries: list[albums.Entry], folders: tuple[str, ...]) -> Iterable[Album]:
        for one in entries:
            if one.kind == "folder":
                yield from of(one.holds, (*folders, one.name))
            its = tuple(films[number].path for number in one.photos if number in films)
            if its:
                yield Album(one.name, folders, one.about, its, len(one.photos) - len(its))

    yield from of(albums.read(library.database), ())


def let_go(library: Library, paths: Iterable[str]) -> int:
    """Forget the videos at these paths, those whose file is not there any more; says how many."""
    wanted = set(paths)
    gone = {
        number: original
        for number, path, original in library.database.execute(ALL)
        if path in wanted and not (library.root / path).exists()
    }
    if gone:
        # (first: stopped in between, they are forgotten the next time)
        _write(library, _read(library) | set(gone.values()))
        with index.keeping(library) as changes:
            changes.whole = True
            _forget(library, list(gone))
            faces.refresh(library)
    return len(gone)


def again(library: Library, settings: config.Config) -> None:
    """After an undo has put an older database in place: what was let go since stays so, and the library
    goes on taking in videos, or not, as before it."""
    given = _read(library)
    if not given:
        return
    library.config.videos = settings.videos
    config.write(library.folder / "library.yaml", library.config)
    _forget(library, [
        number
        for number, path, original in library.database.execute(ALL)
        if original in given and not (library.root / path).exists()
    ])  # fmt: skip


def _forget(library: Library, numbers: list[int]) -> None:
    """Their rows, their pictures, and the albums that had nothing else."""
    database = library.database
    with database:
        emptied: set[int] = set()
        for start in range(0, len(numbers), SOME):
            some = ",".join(map(str, numbers[start : start + SOME]))
            ask = f"SELECT DISTINCT album_id FROM cx_album_photo WHERE photo_id IN ({some})"
            emptied.update(album for (album,) in database.execute(ask))
            database.execute(f"DELETE FROM cx_photo WHERE photo_id IN ({some})")
        for album in emptied:
            database.execute(
                "DELETE FROM cx_album WHERE album_id = ?1"
                " AND NOT EXISTS (SELECT 1 FROM cx_album_photo WHERE album_id = ?1)",
                (album,),
            )
        rows.sweep(database)
    albums.save(library)
    thumbnails.tidy(library)


def _path(library: Library) -> Path:
    return library.database_path.with_name(FILE)


def _read(library: Library) -> set[str]:
    try:
        return set(json.loads(_path(library).read_text("utf-8")))
    except FileNotFoundError:
        return set()


def _write(library: Library, given: set[str]) -> None:
    write_text(_path(library), "[\n" + ",\n".join(map(json.dumps, sorted(given))) + "\n]\n")
