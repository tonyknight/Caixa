"""The page's data files, and the page that reads them (D28).

A page opened from a folder may only load scripts, so the data are scripts too: each file hands one
thing to the page. `names.js` holds every artist, and `tags.js` every person and subject. `videos/<n>.js` holds, for
5,000 videos in columns, only what stills, lists, the query and playing need. What the owner did with them is in `listening/`,
as it changes often; what else is known is in `details/`, loaded when it is looked at. A video is always in the same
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
from itertools import chain, groupby
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

from qvideo import about, library, names, pages
from qvideo.files import write_text
from qvideo.lookup.matching import page
from qvideo.metadata import key as tag_key
from qvideo.pages import VERSION, call
from qvideo.tags import followed
from qvideo.vault import FOLDER, MARK, Vault
from qvideo.words import words

VIDEOS = 5000  # videos in a piece of the index
DETAILS = 100  # in a piece of everything else
SHOWN = "missing_since IS NULL"
ROLES = ("artist", "guest")  # in the index as id * 2 + role
KINDS = (None, "person", "subject")
PLAYS = ("no", "some", "yes")
HEARD = {"aac", "mp3", "opus", "vorbis", None}  # sounds that every browser plays, or none
SOME_WITHOUT_SOUND = (
    "3"  # of those that some play: others may leave out its sound, and say nothing of it
)
STILLS = 4  # of a year
TOGETHER = 25  # artists in a piece of what about.md files say


def write(vault: Vault, changed: Iterable[int] | None = None) -> int:
    """Bring the page's files up to date, and say how many were written.

    `changed`: the videos that are new, changed or gone since the last time; None looks at all.
    """
    if changed is None or _unfinished(vault).exists() or not _marks(vault)[0]:
        return _write(vault, None)  # (or the last time was cut off, or by another version)
    return _write(vault, set(changed))


def _write(vault: Vault, ids: set[int] | None) -> int:
    data, database = vault.page / "data", vault.database
    before, marks = _marks(vault)
    known, written = _known(vault)
    artists, tags = call(_names(database)), call(_tags(database))
    written += write_text(data / "names.js", artists) + write_text(data / "tags.js", tags)
    pieces: list[tuple[int, str]] = []
    beside: list[tuple[int, str]] = []
    count, seconds = 0, 0.0
    for number, videos, length in _pieces(database, VIDEOS):
        count, seconds = count + videos, seconds + length
        if ids is not None and number in before and not any(one // VIDEOS == number for one in ids):
            pieces.append((number, before[number]))
            beside += [(number, marks[number])] if number in marks else []
            continue
        text = call(_videos(database, number))
        written += write_text(data / "videos" / f"{number}.js", text)
        done = _listening(database, number)
        written += _put(data / "listening" / f"{number}.js", done)
        beside += [(number, _mark(call(done)))] if done else []
        pieces.append((number, _mark(text)))
    for name in ("videos", "listening"):
        _tidy(data / name, {number for number, _ in pieces})
    written += _each(vault, "details", DETAILS, ids, _details)
    purpose, said, lists = vault.purpose, followed(database), call({"lists": _playlists(database)})
    written += write_text(data / "playlists.js", lists)
    manifest = {
        "version": VERSION, "vault": vault.config.vault_id, "title": vault.name, "purpose": purpose.purpose, "centre": purpose.centre,
        "words": purpose.words, "views": purpose.views, "columns": purpose.columns, "play": purpose.play,
        "loudness": vault.config.loudness, "count": count, "seconds": round(seconds), "years": _years(database),
        "names": _mark(artists), "tags": _mark(tags), "videos": pieces, "listening": beside, "playlists": _mark(lists), "details": DETAILS,
        "about": known, "together": TOGETHER, "template": about.shown(vault.folder), "back": said.back and asdict(said.back),
    }  # fmt: skip
    written += write_text(data / "manifest.js", call(manifest))
    written += pages.write_vault(vault, count) + library.write(vault)
    _unfinished(vault).unlink(missing_ok=True)
    return written


def _unfinished(vault: Vault) -> Path:
    return vault.page / "unfinished"


@dataclass
class Changes:
    """The videos that changed, and whether the files are to be written for all: an earlier time was
    cut off, so that others may have changed, or they are of another version."""

    videos: set[int]
    whole: bool

    def __bool__(self) -> bool:
        return self.whole or bool(self.videos)


@contextmanager
def keeping(vault: Vault) -> Iterator[Changes]:
    """While videos change: note those that do. The page's files follow at the end, also when it ends
    early; and after a power cut, at the end of the next time."""
    mark = _unfinished(vault)
    changes = Changes(set(), whole=mark.exists() or not _marks(vault)[0])
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.touch()
    try:
        yield changes
    finally:
        _write(vault, None if changes.whole else changes.videos)


@dataclass
class Touched:
    """What was changed in the served page: of which videos the plays, the stars or the place; and whether playlists were."""

    videos: set[int]
    lists: bool = False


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
    for number in sorted({one // VIDEOS for one in touched.videos}):
        piece = _listening(vault.database, number)
        _put(data / "listening" / f"{number}.js", piece)
        marks.pop(number, None)
        marks |= {number: _mark(call(piece))} if piece else {}
    manifest["listening"] = sorted(marks.items())
    if touched.lists:
        lists = call({"lists": _playlists(vault.database)})
        write_text(data / "playlists.js", lists)
        manifest["playlists"] = _mark(lists)
    write_text(data / "manifest.js", call(manifest))


def is_unfinished(root: Path) -> bool:
    """Whether the page's files were being written when something cut it off."""
    return (root / FOLDER / "page" / "unfinished").exists()


def lists(root: Path) -> tuple[str, list[dict[str, Any]]]:
    """The playlists as the page of a vault has them, with their mark."""
    path = root / FOLDER / "page" / "data" / "playlists.js"
    said: list[dict[str, Any]] = _taken(path)["lists"]
    return _mark(path.read_text("utf-8")), said


def texts(root: Path) -> list[list[Any]]:
    """Which pieces there are of what the `about.md` files say, with their marks, as the page of a vault has them."""
    said: list[list[Any]] = _taken(root / FOLDER / "page" / "data" / "manifest.js")["about"]
    return said


def _taken(path: Path) -> Any:
    """What a file of the page holds."""
    return json.loads(path.read_text("utf-8")[len("qvideo.take(") : -len(");\n")])


def _mark(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def _marks(vault: Vault) -> tuple[dict[int, str], dict[int, str]]:
    """Which pieces of videos there are, and of what was done with them, and the mark of each, from the last time; nothing when
    they are of another version."""
    try:
        said = _manifest(vault)
        return dict(said["videos"]), dict(said["listening"])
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
        f"SELECT video_id / {size}, count(*), sum(length_seconds) FROM cx_video WHERE {SHOWN} GROUP BY 1 ORDER BY 1"
    ).fetchall()


def _tidy(folder: Path, there: set[int]) -> None:
    """Remove the pieces no video is in any more."""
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


# --- what is known of the artists ----------------------------------------------------------------------


def _known(vault: Vault) -> tuple[list[tuple[int, str]], int]:
    """What the `about.md` files say, in pieces of 25 artists: which there are, with their marks; and how many files were
    written. A piece is made anew only when one of its files is another than the last time."""
    folder, before = vault.page / "data" / "about", dict(_manifest(vault).get("about", ()))
    rows = vault.database.execute("SELECT name_id, file_sha256, fields, body, notes FROM cx_about ORDER BY 1").fetchall()  # fmt: skip
    pieces, written = [], 0
    for number, some in groupby(rows, key=lambda row: row[0] // TOGETHER):
        of = list(some)
        mark, path = (
            _mark(repr([(about.RENDERED, *row[:2]) for row in of])),
            folder / f"{number}.js",
        )
        pieces.append((number, mark))
        if before.get(number) != mark or not path.exists():
            said = {
                one: {"fields": json.loads(fields), "text": about.as_html(body), "notes": about.as_html(notes)}
                for one, _, fields, body, notes in of
            }  # fmt: skip
            written += write_text(path, call(said))
    _tidy(folder, {number for number, _ in pieces})
    return pieces, written


# --- everyone, the tags, the years -------------------------------------------------------------------


def _names(database: sqlite3.Connection) -> dict[str, Any]:
    """Every artist and guest: the name, its place in lists, how many videos are theirs, and a still of their newest one."""
    videos = dict(
        database.execute(
            "SELECT name_id, count(DISTINCT video_id) FROM cx_credit JOIN cx_video USING (video_id)"
            f" WHERE role = 'artist' AND {SHOWN} GROUP BY 1"
        )
    )
    rows = database.execute(
        "SELECT name_id, name, sort_name, link FROM cx_name WHERE name_id IN"
        f" (SELECT name_id FROM cx_credit JOIN cx_video USING (video_id) WHERE {SHOWN}) ORDER BY name_id"
    ).fetchall()
    return {
        "ids": _runs(one for one, *_ in rows),
        "name": "\n".join(name for _, name, *_ in rows),
        "sort": "\n".join("" if sort == name else sort for _, name, sort, _ in rows),
        "videos": [videos.get(one, 0) for one, *_ in rows],
        "rank": _ranks(sort for _, _, sort, _ in rows),
        "links": {one: some for one, *_, link in rows if (some := _elsewhere(link))},
        "others": _others(
            names.key,
            {one: [name] for one, name, *_ in rows},
            database.execute("SELECT name_id, spelling FROM cx_spelling ORDER BY 1, uses DESC, 2"),
        ),
        "pictures": dict(
            database.execute(
                "SELECT name_id, picture FROM cx_portrait WHERE picture IS NOT NULL ORDER BY 1"
            ).fetchall()
        ),
        "stands": _stands(database, "cx_credit", "name_id", "role"),
    }


def _others(
    key: Callable[[str], str], known: dict[int, list[str]], spellings: Iterable[tuple[int, str]]
) -> dict[int, list[str]]:
    """The other names each is found by: those that are not the same but for capitals, accents and signs."""
    for one, spelling in spellings:
        if one in known and key(spelling) not in map(key, known[one]):
            known[one].append(spelling)
    return {one: some[1:] for one, some in known.items() if some[1:]}


def _elsewhere(link: str | None) -> list[str]:
    """The pages about an artist that the owner named, but for those that only say who is meant."""
    return [one for one in (link or "").splitlines() if not any(page(one))]


def _tags(database: sqlite3.Connection) -> dict[str, Any]:
    """Every person and subject, and what nobody has said yet: the same of each."""
    videos = dict(
        database.execute(
            f"SELECT tag_id, count(DISTINCT video_id) FROM cx_video_tag JOIN cx_video USING (video_id) WHERE {SHOWN} GROUP BY 1"
        )
    )
    rows = [row for row in database.execute("SELECT tag_id, tag, kind, link, tag_key FROM cx_tag WHERE kind IS NOT 'none' ORDER BY tag_id") if row[0] in videos]  # fmt: skip
    who = followed(database)
    said = ((one, name) for one, *_, key in rows if (known := who.of(key)) for name in known.names)
    return {
        "ids": _runs(one for one, *_ in rows),
        "tag": "\n".join(tag for _, tag, *_ in rows),
        "kind": "".join(str(KINDS.index(kind)) for _, _, kind, *_ in rows),
        "videos": [videos[one] for one, *_ in rows],
        "rank": _ranks(tag for _, tag, *_ in rows),
        "links": {one: link.splitlines() for one, _, _, link, _ in rows if link},
        "others": _others(
            tag_key,
            {one: [tag] for one, tag, *_ in rows},
            chain(
                database.execute(
                    "SELECT tag_id, spelling FROM cx_tag_spelling ORDER BY 1, uses DESC, 2"
                ),
                said,
            ),
        ),
        "stands": _stands(database, "cx_video_tag", "tag_id", "position"),
    }


def _stands(database: sqlite3.Connection, table: str, column: str, first: str) -> dict[int, str]:
    """The still that stands for each: of the newest video in which they come first."""
    found: dict[int, str] = {}
    for one, still in database.execute(
        f"SELECT {column}, substr(film_sha256, 1, {MARK}) FROM {table} JOIN cx_video USING (video_id)"
        f" WHERE still IS NOT NULL AND {SHOWN} ORDER BY {first}, cx_date DESC, video_id DESC"
    ):
        found.setdefault(one, still)
    return found


def _years(database: sqlite3.Connection) -> list[tuple[int, int, list[str]]]:
    """Each year with how many videos it has and a few stills from all of it, for the first page; 0 for those without one."""
    rows = database.execute(
        f"SELECT coalesce(cx_year, 0), CASE WHEN still IS NOT NULL THEN substr(film_sha256, 1, {MARK}) END FROM cx_video"
        f" WHERE {SHOWN} ORDER BY 1, cx_date, cx_time, video_id"
    )
    years = []
    for year, group in groupby(rows, key=lambda row: row[0]):
        all_of_it = [still for _, still in group]
        stills = [still for still in all_of_it if still]
        some = stills if len(stills) <= STILLS else [stills[k * len(stills) // STILLS] for k in range(STILLS)]  # fmt: skip
        years.append((year, len(all_of_it), some))
    return years


def _playlists(database: sqlite3.Connection) -> list[dict[str, Any]]:
    """Each with its videos in `of`, by id; one that is not here is -1 for the first of `lost`, -2 for the second."""
    made: dict[int, dict[str, Any]] = {}
    for number, path, mark, *said in database.execute(
        f"SELECT playlist_id, file_path, substr(file_sha256, 1, {MARK}), title, creator, annotation, query, sort FROM cx_playlist"
        " ORDER BY title, file_path"
    ):
        head = dict(zip(("title", "creator", "note", "query", "sort"), said))
        made[number] = {"file": path, "mark": mark, **{key: value for key, value in head.items() if value}, "of": [], "lost": []}  # fmt: skip
    for number, one, *said in database.execute(
        f"SELECT playlist_id, CASE WHEN {SHOWN} THEN video_id END, title, creator FROM cx_playlist_entry"
        " LEFT JOIN (SELECT video_id, missing_since FROM cx_video) USING (video_id) ORDER BY playlist_id, position"
    ):
        held = made[number]
        if one is None:
            held["lost"].append([value or "" for value in said])
        held["of"].append(-len(held["lost"]) if one is None else one)
    return list(made.values())


# --- the videos --------------------------------------------------------------------------------------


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
    """A video's many values; `sql` gives (video_id, …) and ends in WHERE."""
    rows = database.execute(
        f"{sql} video_id BETWEEN ? AND ? ORDER BY video_id, 2, 3", (first, last)
    )
    return {one: [row[1:] for row in group] for one, group in groupby(rows, key=lambda row: row[0])}


CREDITS = "SELECT video_id, role, position, name_id FROM cx_credit WHERE"
TAGS = "SELECT video_id, position, tag_id FROM cx_video_tag JOIN cx_tag USING (tag_id) WHERE kind IS NOT 'none' AND"
GENRES = (
    "SELECT video_id, genre_key, genre FROM cx_video_genre JOIN cx_genre USING (genre_id) WHERE"
)


def _videos(database: sqlite3.Connection, number: int) -> dict[str, Any]:
    first, last = number * VIDEOS, number * VIDEOS + VIDEOS - 1
    credits, tags, genres = (_many(database, sql, first, last) for sql in (CREDITS, TAGS, GENRES))
    types, combined, days, folders = _Numbers(), _Numbers(), _Numbers(), _Numbers()
    lines: dict[str, list[str]] = {name: [] for name in ("title", "text", "file", "mark", "plays")}
    columns = "folder date time length genre type added pictures loud peak parts tags".split()
    piece: dict[str, Any] = {name: [] for name in columns}
    ids: list[int] = []
    who: list[int] = []
    tagged: list[int] = []
    notes: list[Any] = []  # flat: the row, and what else its name says
    for row, (one, path, name, kind, mark, plays, length, title, note, caption, date, time, added, still, strip, loud, peak, sound) in enumerate(
        database.execute(
            f"SELECT video_id, file_path, file_name, file_type, substr(film_sha256, 1, {MARK}), v.plays, length_seconds, cx_title, cx_note, cx_caption,"
            " cx_date, cx_time, min(v.added_at, coalesce(l.added_at, v.added_at)), still, strip_pictures, loudness_lufs, loudest_peak_dbfs, sound_kind"
            f" FROM cx_video v LEFT JOIN cx_listening l USING (film_sha256) WHERE {SHOWN} AND video_id BETWEEN ? AND ? ORDER BY video_id",
            (first, last),
        )
    ):  # fmt: skip
        ids.append(one)
        shown = _line(title or "")
        lines["title"].append(shown)
        # (each apart, so that words are not found across them)
        lines["text"].append("".join(f"{words(said)} " for said in (title or os.path.splitext(name)[0], note, caption) if said).rstrip())  # fmt: skip
        lines["file"].append(_line(name).replace(shown, "\t", 1) if shown else _line(name))
        lines["mark"].append(mark)
        lines["plays"].append(SOME_WITHOUT_SOUND if plays == "some" and sound not in HEARD else str(PLAYS.index(plays)))  # fmt: skip
        if note:
            notes += [row, note]
        piece["folder"].append(folders.of(path[: -len(name) - 1]))
        piece["date"].append(date_number(date))
        piece["time"].append(_seconds(time))
        piece["length"].append(round(length * 10))
        piece["genre"].append(combined.of(tuple(genre for _, genre in genres.get(one, ()))))
        piece["type"].append(types.of(kind))
        piece["added"].append(days.of(date_number(added[:10])))
        piece["pictures"].append(
            (1 + strip) if still else 0
        )  # its still, and how many are in its strip
        piece["loud"].append(_tenths(loud))
        piece["peak"].append(_tenths(peak))
        parts = [name_id * 2 + ROLES.index(role) for role, _, name_id in credits.get(one, ())]
        of = list(dict.fromkeys(tag for _, tag in tags.get(one, ())))
        piece["parts"].append(len(parts))
        piece["tags"].append(len(of))
        who += parts
        tagged += of
    return {
        "n": len(ids), "ids": _runs(ids), "title": "\n".join(lines["title"]), "text": "\n".join(lines["text"]), "file": "\n".join(lines["file"]),
        "mark": "".join(lines["mark"]), "plays": "".join(lines["plays"]), **piece, "who": who, "tagged": tagged, "notes": notes,
        "types": types.values, "genres": combined.values, "days": days.values, "folders": folders.values,
    }  # fmt: skip


PLAYED = "SELECT video_id, played_at, 0 FROM cx_play JOIN cx_video USING (film_sha256) WHERE"


def _listening(database: sqlite3.Connection, number: int) -> dict[str, Any] | None:
    """What the owner did with the videos of a piece, in the same order. Times are minutes since the year 2000."""
    first, last = number * VIDEOS, number * VIDEOS + VIDEOS - 1
    played = _many(database, PLAYED, first, last)
    columns: dict[str, list[int]] = {name: [] for name in ("plays", "last", "stars", "place", "left")}  # fmt: skip
    for one, many, when, stars, place, left in database.execute(
        "SELECT video_id, coalesce(plays, 0), last_played_at, coalesce(stars, cx_stars, 0), coalesce(place_seconds, 0), place_at"
        f" FROM (SELECT video_id, film_sha256, cx_stars FROM cx_video WHERE {SHOWN} AND video_id BETWEEN ? AND ?)"
        " LEFT JOIN cx_listening USING (film_sha256) ORDER BY video_id",
        (first, last),
    ):
        times = [_minutes(at) for at, _ in played.get(one, ())] + ([_minutes(when)] if when else [])
        columns["plays"].append(many + len(played.get(one, ())))
        columns["last"].append(max(times, default=0))
        columns["stars"].append(round(stars * 10))
        columns["place"].append(int(place))
        columns["left"].append(_minutes(left or when) if place and (left or when) else 0)
    return {name: values for name, values in columns.items() if any(values)} or None


def _minutes(when: str) -> int:
    return round((datetime.fromisoformat(when.replace("Z", "+00:00")) - datetime(2000, 1, 1, tzinfo=timezone.utc)).total_seconds() // 60)  # fmt: skip


ONE = [
    "file_size_bytes", "film_sha256", "came_as", "container", "picture_kind", "sound_kind", "width", "height", "frame_rate",
    "bit_rate", "read_error", "cx_caption", "cx_date", "cx_time", "cx_utc_offset", "cx_place", "cx_latitude", "cx_longitude", "cx_camera_make",
    "cx_camera_model", "beside",
]  # fmt: skip
CONFLICTS = "SELECT video_id, field, source_tag, losing_value FROM cx_value_conflict WHERE"
SOURCES = "SELECT video_id, field, source_tag FROM cx_value_source WHERE"


def _details(database: sqlite3.Connection, number: int) -> dict[int, dict[str, Any]]:
    first, last = number * DETAILS, number * DETAILS + DETAILS - 1
    conflicts = _many(database, CONFLICTS, first, last)
    sources = _many(database, SOURCES, first, last)
    found: dict[int, dict[str, Any]] = {}
    for one, *values in database.execute(
        f"SELECT video_id, {', '.join(ONE)} FROM cx_video WHERE {SHOWN} AND video_id BETWEEN ? AND ? ORDER BY 1",
        (first, last),
    ):
        said = {key: value for key, value in zip(ONE, values) if value not in (None, "", 0, "[]")}
        if one in conflicts:  # only where places disagreed: which one was believed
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


def _seconds(time: str | None) -> int:
    """`18:30:05` as the second of the day; -1 when it is not known."""
    if not time:
        return -1
    hours, minutes, *rest = (int(one) for one in time.split(":"))
    return hours * 3600 + minutes * 60 + (rest[0] if rest else 0)


def date_number(date: str | None) -> int:
    """`2004-07-04` as 20040704; what is not known is zeros, and no date is 0."""
    return int(re.sub(r"\D", "", date)[:8].ljust(8, "0")) if date else 0
