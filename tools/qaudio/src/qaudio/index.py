"""The page's data files, and the page that reads them (D30, D31).

A page opened from a folder may only load scripts, so the data are scripts too: each file hands one
thing to the page. `names.js` and `albums.js` hold everyone and every album. `songs/<n>.js` holds, for
5,000 recordings in columns, only what lists, the query and playing need. What the owner did with them is in `listening/`,
as it changes often; what else is known is in `credits/`, `lyrics/` and `details/`, loaded when it is looked at. A recording is always in the same
piece, worked out from its id, so a change rewrites few files.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

from qaudio import about, answers, library, pages
from qaudio.files import write_text
from qaudio.pages import VERSION, call
from qaudio.vault import FOLDER, Vault
from qaudio.words import words

SONGS = 5000  # recordings in a piece of the index
LYRICS = 500  # in a piece of lyrics
DETAILS = 100  # in a piece of everything else
TOGETHER = 25  # in a piece of what about.md files say
MARK = 16  # characters of the fingerprint: enough to name a recording
SHOWN = "missing_since IS NULL"
MANY = 0  # the owner of an album of many artists
UNKNOWN = -1  # of an album whose artist no tag says

# What someone did: in the main index as id * 8 + role, for lists and the query.
ROLES = ("artist", "guest", "composer", "show", "station", "host")
# The others, in `credits/` as id * 16 + role.
OTHERS = (
    "album_artist", "lyricist", "arranger", "conductor", "performer", "remixer", "producer", "engineer", "cast", "writer",
    "director",
)  # fmt: skip


def write(vault: Vault, changed: Iterable[int] | None = None) -> int:
    """Bring the page's files up to date, and say how many were written.

    `changed`: the recordings that are new, changed or gone since the last time; None looks at all.
    """
    if changed is None or _unfinished(vault).exists() or not _marks(vault)[0]:
        return _write(vault, None)  # (or the last time was cut off, or by another version)
    return _write(vault, set(changed))


def _write(vault: Vault, ids: set[int] | None) -> int:
    data, database = vault.page / "data", vault.database
    before, marks = _marks(vault)
    names, albums = call(_names(database)), call(_albums(database))
    written = write_text(data / "names.js", names) + write_text(data / "albums.js", albums)
    pieces: list[tuple[int, str]] = []
    beside: dict[str, list[tuple[int, str]]] = {name: [] for name in BESIDE}
    count, seconds = 0, 0.0
    for number, songs, length in _pieces(database, SONGS):
        count, seconds = count + songs, seconds + length
        if ids is not None and number in before and not any(one // SONGS == number for one in ids):
            pieces.append((number, before[number]))
            for name, has in marks.items():
                beside[name] += [(number, has[number])] if number in has else []
            continue
        text = call(_songs(database, number))
        written += write_text(data / "songs" / f"{number}.js", text)
        for name, make in BESIDE.items():
            piece = make(database, number)
            written += _put(data / name / f"{number}.js", piece)
            beside[name] += [(number, _mark(call(piece)))] if piece else []
        pieces.append((number, _mark(text)))
    for name in ("songs", *BESIDE):
        _tidy(data / name, {number for number, _ in pieces})
    written += _each(vault, "lyrics", LYRICS, ids, _lyrics)
    written += _each(vault, "details", DETAILS, ids, _details)
    purpose, lists = vault.purpose, call({"lists": _playlists(database)})
    known, more = _known(vault)
    written += more
    back = answers.read(vault.folder / answers.FILE).back
    manifest = {
        "version": VERSION, "vault": vault.config.vault_id, "title": vault.name, "purpose": purpose.purpose, "centre": purpose.centre,
        "words": purpose.words, "views": purpose.views, "columns": purpose.columns, "play": purpose.play,
        "loudness": vault.config.loudness, "count": count, "seconds": round(seconds),
        "names": _mark(names), "albums": _mark(albums), "songs": pieces, **beside, "playlists": _mark(lists), "details": DETAILS,
        "lyrics": {"each": LYRICS, "pieces": sorted(int(one.stem) for one in (data / "lyrics").glob("*.js"))},
        "back": back and asdict(back), "about": known, "together": TOGETHER, "templates": {kind: about.shown(kind, vault.folder) for kind in about.KINDS},
    }  # fmt: skip
    written += write_text(data / "playlists.js", lists)
    written += write_text(data / "manifest.js", call(manifest))
    written += pages.write_vault(vault, count) + library.write(vault)
    _unfinished(vault).unlink(missing_ok=True)
    return written


def _unfinished(vault: Vault) -> Path:
    return vault.page / "unfinished"


def is_unfinished(root: Path) -> bool:
    """Whether the page's files were being written when something cut it off."""
    return (root / FOLDER / "page" / "unfinished").exists()


@dataclass
class Changes:
    """The recordings that changed, and whether the files are to be written for all: an earlier time was
    cut off, so that others may have changed, or they are of another version."""

    recordings: set[int]
    whole: bool

    def __bool__(self) -> bool:
        return self.whole or bool(self.recordings)


@contextmanager
def keeping(vault: Vault) -> Iterator[Changes]:
    """While recordings change: note those that do. The page's files follow at the end, also when it ends
    early; and after a power cut, at the end of the next time."""
    mark = _unfinished(vault)
    changes = Changes(set(), whole=mark.exists() or not _marks(vault)[0])
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.touch()
    try:
        yield changes
    finally:
        _write(vault, None if changes.whole else changes.recordings)


@dataclass
class Touched:
    """What a change in the served page touched: recordings, the playlists, what `about.md` files say."""

    recordings: set[int]
    lists: bool = False
    texts: bool = False


@contextmanager
def touching(vault: Vault) -> Iterator[Touched]:
    """While the served page changes something: note what. Only the pieces it is in are written, as nothing else can be different."""
    mark, touched = _unfinished(vault), Touched(set())
    manifest = {} if mark.exists() else _manifest(vault)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.touch()
    try:
        yield touched
    finally:
        if manifest:
            _touch(vault, manifest, touched)
            mark.unlink(missing_ok=True)
        else:
            _write(vault, None)


def _touch(vault: Vault, manifest: dict[str, Any], touched: Touched) -> None:
    data, marks = vault.page / "data", dict(manifest["listening"])
    for number in sorted({one // SONGS for one in touched.recordings}):
        piece = _listening(vault.database, number)
        _put(data / "listening" / f"{number}.js", piece)
        marks.pop(number, None)
        marks |= {number: _mark(call(piece))} if piece else {}
    manifest["listening"] = sorted(marks.items())
    if touched.lists:
        lists = call({"lists": _playlists(vault.database)})
        write_text(data / "playlists.js", lists)
        manifest["playlists"] = _mark(lists)
    if touched.texts:
        manifest["about"], _ = _known(vault)
    write_text(data / "manifest.js", call(manifest))


def lists(root: Path) -> tuple[str, list[dict[str, Any]]]:
    """The playlists as the page of a vault has them, with their mark."""
    text = (root / FOLDER / "page" / "data" / "playlists.js").read_text("utf-8")
    said: list[dict[str, Any]] = json.loads(text[len("qaudio.take(") : -len(");\n")])["lists"]
    return _mark(text), said


def texts(root: Path) -> dict[str, list[list[Any]]]:
    """Which pieces there are of what the `about.md` files say, with their marks, as the page of a vault has them."""
    said: dict[str, list[list[Any]]] = _taken(root / FOLDER / "page" / "data" / "manifest.js")[
        "about"
    ]
    return said


def _taken(path: Path) -> Any:
    """What a file of the page holds."""
    return json.loads(path.read_text("utf-8")[len("qaudio.take(") : -len(");\n")])


def _mark(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def _marks(vault: Vault) -> tuple[dict[int, str], dict[str, dict[int, str]]]:
    """Which pieces of songs there are, and of what stands beside them, and the mark of each, from the last time; nothing when
    they are of another version."""
    try:
        said = _manifest(vault)
        return dict(said["songs"]), {name: dict(said[name]) for name in BESIDE}
    except (KeyError, TypeError, ValueError):
        return {}, {}


def _manifest(vault: Vault) -> dict[str, Any]:
    """That of the last time; empty when it is of another version."""
    try:
        said = _taken(vault.page / "data" / "manifest.js")
    except (OSError, ValueError):
        return {}
    return said if isinstance(said, dict) and said.get("version") == VERSION else {}


def _pieces(database: sqlite3.Connection, size: int) -> list[tuple[int, int, float]]:
    return database.execute(
        f"SELECT recording_id / {size}, count(*), sum(length_seconds) FROM cx_recording WHERE {SHOWN}"
        " GROUP BY 1 ORDER BY 1"
    ).fetchall()


def _tidy(folder: Path, there: set[int]) -> None:
    """Remove the pieces no recording is in any more."""
    for path in folder.glob("*.js"):
        if int(path.stem) not in there:
            path.unlink()


def _put(path: Path, data: Any) -> int:
    """Write a piece; without anything in it, there is none."""
    if data:
        return write_text(path, call(data))
    path.unlink(missing_ok=True)
    return 0


def _each(
    vault: Vault,
    name: str,
    size: int,
    ids: set[int] | None,
    make: Callable[[sqlite3.Connection, int], Any],
) -> int:
    folder = vault.page / "data" / name
    if ids is not None:
        numbers = sorted({one // size for one in ids})
    else:
        numbers = [number for number, _, _ in _pieces(vault.database, size)]
        _tidy(folder, set(numbers))
    return sum(_put(folder / f"{number}.js", make(vault.database, number)) for number in numbers)


# --- what is known of them ---------------------------------------------------------------------------


def _known(vault: Vault) -> tuple[dict[str, list[tuple[int, str]]], int]:
    """What the `about.md` files say, in pieces of 25 names or albums: which there are, with their marks; and how
    many files were written. A piece is made anew only when one of its files is another than the last time.
    """
    ask, before = vault.database.execute, _manifest(vault).get("about", {})
    folder = vault.page / "data" / "about"
    pieces: dict[str, list[tuple[int, str]]] = {}
    written, files = 0, set()
    for part, column in (("names", "name_id"), ("albums", "release_id")):
        pieces[part], marks = [], dict(before.get(part, ()))
        rows = ask(f"SELECT {column}, kind, file_sha256, fields, body, notes FROM cx_about WHERE {column} ORDER BY 1, about_id DESC").fetchall()  # fmt: skip
        for number, some in groupby(rows, key=lambda row: row[0] // TOGETHER):
            of = list(some)
            mark = _mark(repr([(about.RENDERED, *row[:3]) for row in of]))
            path = folder / f"{part}-{number}.js"
            pieces[part].append((number, mark))
            files.add(path.name)
            if marks.get(number) != mark or not path.exists():
                said = {
                    one: {"kind": kind, "fields": json.loads(fields), "text": about.as_html(body), "notes": about.as_html(notes), **({"written": notes} if notes else {})}
                    for one, kind, _, fields, body, notes in of
                }  # fmt: skip
                written += write_text(path, call(said))
    for path in folder.glob("*.js"):
        if path.name not in files:
            path.unlink()
    return pieces, written


# --- everyone, and the albums ------------------------------------------------------------------------


def _names(database: sqlite3.Connection) -> dict[str, Any]:
    """Everyone with a part in something: the name, its place in lists, and for how many recordings and
    albums they stand in the centre."""
    songs = dict(
        database.execute(
            "SELECT name_id, count(DISTINCT recording_id) FROM cx_credit JOIN cx_recording USING (recording_id)"
            f" WHERE role IN ('artist', 'show') AND {SHOWN} GROUP BY 1"
        )
    )
    albums = dict(
        database.execute(
            "SELECT name_id, count(*) FROM cx_release WHERE name_id IS NOT NULL AND release_id IN"
            f" (SELECT release_id FROM cx_recording WHERE {SHOWN}) GROUP BY 1"
        )
    )
    rows = database.execute(
        "SELECT name_id, name, sort_name, link, cover FROM cx_name WHERE name_id IN (SELECT name_id FROM cx_credit JOIN cx_recording"
        f" USING (recording_id) WHERE {SHOWN}) OR name_id IN (SELECT name_id FROM cx_release) ORDER BY name_id"
    ).fetchall()
    return {
        "ids": _runs(one for one, *_ in rows),
        "name": "\n".join(name for _, name, *_ in rows),
        "sort": "\n".join("" if sort == name else sort for _, name, sort, *_ in rows),
        "songs": [songs.get(one, 0) for one, *_ in rows],
        "albums": [albums.get(one, 0) for one, *_ in rows],
        "rank": _ranks(sort for _, _, sort, *_ in rows),
        "links": {one: some for one, _, _, link, _ in rows if link and (some := _elsewhere(link))},
        "pictures": dict(
            database.execute(
                "SELECT name_id, picture FROM cx_portrait WHERE name_id AND picture IS NOT NULL ORDER BY 1"
            ).fetchall()
        ),
        "stands": {one: cover for one, *_, cover in rows if cover},
    }


def _elsewhere(link: str) -> list[str]:
    """The pages about someone, but for those that only say who is meant."""
    return [one for one in link.splitlines() if not answers.WHO.match(one)]


def _albums(database: sqlite3.Connection) -> dict[str, Any]:
    rows = database.execute(
        "SELECT release_id, cx_album, name_id, of_many_artists, cx_year, cover, discs, folder, loudness_lufs, cx_release_type"
        f" FROM cx_release WHERE release_id IN (SELECT release_id FROM cx_recording WHERE {SHOWN}) ORDER BY release_id"
    ).fetchall()
    covers, kinds = _Numbers(), _Numbers()
    return {
        "ids": _runs(row[0] for row in rows),
        "title": "\n".join(_line(row[1]) for row in rows),
        "rank": _ranks(row[1] for row in rows),
        "of": [MANY if many else name or UNKNOWN for _, _, name, many, *_ in rows],
        "year": [row[4] or 0 for row in rows],
        "cover": [covers.of(row[5]) if row[5] else -1 for row in rows],
        "covers": covers.values,
        "discs": [row[6] for row in rows],
        "folder": "\n".join(_line(row[7] or "") for row in rows),
        "loud": [_tenths(row[8]) for row in rows],
        "kind": [kinds.of(row[9].lower()) if row[9] else -1 for row in rows],
        "kinds": kinds.values,
    }


def _playlists(database: sqlite3.Connection) -> list[dict[str, Any]]:
    """Each with its recordings in `of`, by id; one that is not here is -1 for the first of `lost`, -2 for the second."""
    made: dict[int, dict[str, Any]] = {}
    for number, path, mark, *said in database.execute(
        "SELECT playlist_id, file_path, substr(file_sha256, 1, 16), title, creator, annotation, query, sort FROM cx_playlist ORDER BY title, file_path"
    ):
        head = dict(zip(("title", "creator", "note", "query", "sort"), said))
        made[number] = {"file": path, "mark": mark, **{key: value for key, value in head.items() if value}, "of": [], "lost": []}  # fmt: skip
    for number, one, *said in database.execute(
        f"SELECT playlist_id, CASE WHEN {SHOWN} THEN recording_id END, title, creator, album FROM cx_playlist_entry"
        " LEFT JOIN (SELECT recording_id, missing_since FROM cx_recording) USING (recording_id) ORDER BY playlist_id, position"
    ):
        held = made[number]
        if one is None:
            held["lost"].append([value or "" for value in said])
        held["of"].append(-len(held["lost"]) if one is None else one)
    return list(made.values())


# --- the recordings ----------------------------------------------------------------------------------


class _Numbers:
    """The different values of a column, each written once and named by its place in the list."""

    def __init__(self) -> None:
        self.values: list[Any] = []
        self._place: dict[Any, int] = {}

    def of(self, value: Any) -> int:
        place = self._place.get(value)
        if place is None:
            place = self._place[value] = len(self.values)
            self.values.append(value)
        return place


def _runs(ids: Iterable[int]) -> list[int]:
    """Numbers as runs, flat: the first of each, and how many follow one another."""
    runs: list[int] = []
    for one in ids:
        if runs and runs[-2] + runs[-1] == one:
            runs[-1] += 1
        else:
            runs += [one, 1]
    return runs


def _ranks(texts: Iterable[str]) -> list[int]:
    """Each one's place when all are in the order of the alphabet, without regard to capitals and accents."""
    keys = [words(text) or text for text in texts]
    ranks = [0] * len(keys)
    for rank, place in enumerate(sorted(range(len(keys)), key=keys.__getitem__)):
        ranks[place] = rank
    return ranks


def _many(database: sqlite3.Connection, sql: str, first: int, last: int) -> dict[int, list[Any]]:
    """A recording's many values; `sql` gives (recording_id, …) and ends in WHERE."""
    rows = database.execute(
        f"{sql} recording_id BETWEEN ? AND ? ORDER BY recording_id, 2, 3", (first, last)
    )
    return {one: [row[1:] for row in group] for one, group in groupby(rows, key=lambda row: row[0])}


CREDITS = "SELECT recording_id, role, position, name_id, detail, spelling FROM cx_credit WHERE"
GENRES = "SELECT recording_id, rg.rowid, 0, genre FROM cx_recording_genre rg JOIN cx_genre USING (genre_id) WHERE"


def _songs(database: sqlite3.Connection, number: int) -> dict[str, Any]:
    first, last = number * SONGS, number * SONGS + SONGS - 1
    credits = _many(database, CREDITS, first, last)
    genres = _many(database, GENRES, first, last)
    kinds, combined, days, folders = _Numbers(), _Numbers(), _Numbers(), _Numbers()
    lines: dict[str, list[str]] = {name: [] for name in ("title", "text", "file", "mark")}
    columns = "album disc track date length parts genre kind loud peak added".split()
    piece: dict[str, Any] = {name: [] for name in columns}
    ids: list[int] = []
    who: list[int] = []
    folder_of: list[int] = []  # flat: the row, and its folder, where it is not the album's
    cover_of: list[Any] = []  # the same for a cover
    playable: list[Any] = []
    rows = database.execute(
        "SELECT recording_id, file_path, file_name, sound_sha256, sound_kind, length_seconds, r.loudness_lufs, loudest_peak_dbfs,"
        " cx_title, r.release_id, cx_disc_number, cx_track_number, cx_date, min(r.added_at, coalesce(l.added_at, r.added_at)), r.cover,"
        " playable_path, a.folder, a.cover, show_id FROM cx_recording r LEFT JOIN cx_release a USING (release_id)"
        f" LEFT JOIN cx_listening l USING (sound_sha256) WHERE {SHOWN} AND recording_id BETWEEN ? AND ?"
        " ORDER BY recording_id",
        (first, last),
    )
    for row, (
        one,
        path,
        name,
        sound,
        kind,
        length,
        loud,
        peak,
        title,
        album,
        disc,
        track,
        date,
        added,
        *said,
    ) in enumerate(rows):
        cover, copy, album_folder, album_cover, show = said
        shown = _line(title or os.path.splitext(name)[0])
        ids.append(one)
        lines["title"].append(shown)
        lines["text"].append(words(shown))
        lines["file"].append(_line(name).replace(shown, "\t", 1))
        lines["mark"].append(sound[:MARK])
        folder = path[: -len(name) - 1]
        if folder != (album_folder or ""):
            folder_of += [row, folders.of(folder)]
        if cover != album_cover and (cover or show):  # (an episode without one has its show's, not the album's)
            cover_of += [row, cover or ""]
        if copy:
            playable += [row, copy]
        piece["album"].append(album or 0)
        piece["disc"].append(disc or 0)
        piece["track"].append(track or 0)
        piece["date"].append(date_number(date))
        piece["length"].append(round(length * 10))
        piece["kind"].append(kinds.of(kind))
        piece["loud"].append(_tenths(loud))
        piece["peak"].append(_tenths(peak))
        piece["added"].append(days.of(date_number(added[:10])))
        piece["genre"].append(combined.of(tuple(genre for _, _, genre in genres.get(one, ()))))
        parts = [
            name_id * 8 + ROLES.index(role)
            for role, _, name_id, *_ in sorted(
                credits.get(one, ()), key=lambda c: (ROLES + OTHERS).index(c[0])
            )
            if role in ROLES
        ]
        piece["parts"].append(len(parts))
        who += parts
    return {
        "n": len(ids), "ids": _runs(ids), "title": "\n".join(lines["title"]), "text": "\n".join(lines["text"]),
        "file": "\n".join(lines["file"]), "mark": "".join(lines["mark"]), **piece, "who": who, "kinds": kinds.values,
        "genres": combined.values, "days": days.values, "folders": folders.values, "folderOf": folder_of, "coverOf": cover_of,
        "playable": playable,
    }  # fmt: skip


def _credits(database: sqlite3.Connection, number: int) -> dict[str, Any] | None:
    """What everyone else did on the recordings of a piece, in the same order as the piece."""
    first, last = number * SONGS, number * SONGS + SONGS - 1
    credits = _many(database, CREDITS, first, last)
    details = _Numbers()
    parts: list[int] = []
    who: list[int] = []
    detail_of: list[int] = []  # flat: the place in `who`, and the detail
    for (one,) in database.execute(
        f"SELECT recording_id FROM cx_recording WHERE {SHOWN} AND recording_id BETWEEN ? AND ? ORDER BY 1",
        (first, last),
    ):
        others = [credit for credit in credits.get(one, ()) if credit[0] in OTHERS]
        parts.append(len(others))
        for role, _, name_id, detail, _ in others:
            if detail:
                detail_of += [len(who), details.of(detail)]
            who.append(name_id * 16 + OTHERS.index(role))
    return (
        {"parts": parts, "who": who, "detailOf": detail_of, "details": details.values}
        if who
        else None
    )


def _listening(database: sqlite3.Connection, number: int) -> dict[str, Any] | None:
    """What the owner did with the recordings of a piece, in the same order. Times are minutes since the year 2000."""
    first, last = number * SONGS, number * SONGS + SONGS - 1
    plays = _many(database, PLAYS, first, last)
    columns: dict[str, list[int]] = {name: [] for name in ("plays", "last", "stars", "heard", "place", "left")}  # fmt: skip
    before: list[int] = []  # flat: the row, and when it was played before the last time
    for row, (one, many, when, stars, heard, place, left) in enumerate(
        database.execute(
            "SELECT recording_id, coalesce(plays, 0), last_played_at, coalesce(stars, cx_stars, 0), heard_at, coalesce(place_seconds, 0), place_at FROM cx_recording"
            f" LEFT JOIN cx_listening USING (sound_sha256) WHERE {SHOWN} AND recording_id BETWEEN ? AND ? ORDER BY recording_id",
            (first, last),
        )
    ):
        times = sorted(
            {*(_minutes(at) for at, _ in plays.get(one, ())), *([_minutes(when)] if when else [])}
        )
        columns["plays"].append(many + len(plays.get(one, ())))
        columns["last"].append(times[-1] if times else 0)
        columns["stars"].append(round(stars * 10))
        columns["heard"].append(_minutes(heard) if heard else 0)
        columns["place"].append(int(place))
        columns["left"].append(_minutes(left or when) if place and (left or when) else 0)
        for at in times[:-1]:
            before += [row, at]
    said = {name: values for name, values in {**columns, "before": before}.items() if any(values)}
    return said or None


PLAYS = (
    "SELECT recording_id, played_at, 0 FROM cx_play JOIN cx_recording USING (sound_sha256) WHERE"
)


def _minutes(when: str) -> int:
    return round((datetime.fromisoformat(when.replace("Z", "+00:00")) - datetime(2000, 1, 1, tzinfo=timezone.utc)).total_seconds() // 60)  # fmt: skip


BESIDE: dict[str, Callable[[sqlite3.Connection, int], dict[str, Any] | None]] = {
    "credits": _credits,
    "listening": _listening,
}


def _lyrics(database: sqlite3.Connection, number: int) -> dict[int, str]:
    first, last = number * LYRICS, number * LYRICS + LYRICS - 1
    return dict(
        database.execute(
            f"SELECT recording_id, lyrics FROM cx_lyrics JOIN cx_recording USING (recording_id) WHERE {SHOWN}"
            " AND recording_id BETWEEN ? AND ? ORDER BY 1",
            (first, last),
        )
    )


ONE = [
    "file_path", "file_size_bytes", "sound_sha256", "converted_from", "playable_path", "sound_kind", "bit_rate", "sample_rate",
    "bit_depth", "channels", "loudness_lufs", "loudest_peak_dbfs", "read_error", "cx_subtitle", "cx_track_count",
    "cx_disc_count", "cx_grouping", "cx_comment", "cx_description", "cx_language", "cx_isrc", "cx_bpm", "cx_stars", "cx_date_released",
    "cx_date_first_released", "cx_date_recorded", "cx_date_broadcast", "cx_date_purchased", "cx_musicbrainz_recording_id",
    "EXISTS (SELECT 1 FROM cx_lyrics l WHERE l.recording_id = r.recording_id) AS lyrics",
]  # fmt: skip
CONFLICTS = "SELECT recording_id, field, source_tag, losing_value FROM cx_value_conflict WHERE"
SOURCES = (  # only where tags disagreed: which one was believed
    "SELECT DISTINCT recording_id, field, s.source_tag FROM cx_value_source s"
    " JOIN cx_value_conflict USING (recording_id, field) WHERE"
)


def _details(database: sqlite3.Connection, number: int) -> dict[int, dict[str, Any]]:
    first, last = number * DETAILS, number * DETAILS + DETAILS - 1
    conflicts = _many(database, CONFLICTS, first, last)
    sources = _many(database, SOURCES, first, last)
    found: dict[int, dict[str, Any]] = {}
    keys = [name.split(" AS ")[-1] for name in ONE]
    for one, *values in database.execute(
        f"SELECT recording_id, {', '.join(ONE)} FROM cx_recording r WHERE {SHOWN} AND recording_id BETWEEN ? AND ? ORDER BY 1",
        (first, last),
    ):
        said = {key: value for key, value in zip(keys, values) if value not in (None, "", 0)}
        if one in conflicts:
            said["conflicts"] = conflicts[one]
            said["sources"] = dict(sources.get(one, ()))
        found[one] = said
    return found


def _tenths(value: float | None) -> int:
    """A loudness in tenths; 0, which no real sound has, for not known."""
    return round(value * 10) if value is not None else 0


def _line(text: str) -> str:
    """Text that stays on one line of a list."""
    return re.sub(r"[\t\n\r]", " ", text)


def date_number(date: str | None) -> int:
    """`1942-06-17` as 19420617; what is not known is zeros, and no date is 0."""
    return int(re.sub(r"\D", "", date)[:8].ljust(8, "0")) if date else 0
