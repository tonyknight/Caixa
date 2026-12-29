"""The gallery's data files, and the page that reads them (D16).

A page opened from a folder may only load scripts, so the data are scripts too: each file hands one
piece to the page. `photos-<n>.js` holds, for 5,000 photos in columns, only what the panels, the
query and the grid need; `full/<n>.js` holds everything about 100 photos, loaded when one is looked
at. A photo is always in the same piece, worked out from its id, so a change rewrites few files.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import resources
from itertools import groupby
from pathlib import Path
from typing import Any, Iterable, Iterator

from qfoto import albums, live, people, streets
from qfoto.errors import QfotoError
from qfoto.files import write_bytes, write_text
from qfoto.library import Library
from qfoto.months import MONTHS
from qfoto.thumbnails import LARGE, SMALL
from qfoto.words import fold, words

VERSION = 6  # of these files' form
PIECE = 5000  # photos in a piece of the index
FULL = 100  # photos in a piece of full metadata
MARK = 16  # characters of the original fingerprint: enough to name a photo
SHOWN = f"{live.THERE} AND NOT {live.CLIP}"  # the clip of a Live Photo is seen with its photo
SCRIPTS = (
    "query address store search tree people suggest albums layout grid box panel about info detail"
    " marks chart map changes".split()
)  # core comes before them, gallery after
# The page's own files, read as qfoto starts: it may be updated while a long import runs, and what
# a running qfoto writes has to be of one version. (The map, 260 files, is whole in itself.)
FILES = {
    one.name: one.read_bytes()
    for one in (resources.files("qfoto") / "gallery").iterdir()
    if one.is_file() and not one.name.startswith(".")
}


def write(library: Library, changed: Iterable[int] | None = None) -> int:
    """Bring the gallery's files up to date, and say how many were written.

    `changed`: the photos that are new, changed or gone since the last time; None looks at all.
    """
    if changed is None or _unfinished(library).exists() or not _marks(library):
        return _write(library, None)  # (or the last time was cut off, or by another version)
    return _write(library, set(changed))


def _write(library: Library, ids: set[int] | None) -> int:
    data = library.gallery / "data"
    if ids:
        ids = ids | _belonging(library.database, ids)
    before = _marks(library)
    written = 0
    pieces: list[tuple[int, str]] = []
    count = 0
    for number, photos in _pieces(library.database):
        count += photos
        if ids is not None and number in before and not any(i // PIECE == number for i in ids):
            pieces.append((number, before[number]))
            continue
        text = _call("piece", number, _piece(library.database, number))
        written += write_text(data / f"photos-{number}.js", text)
        pieces.append((number, hashlib.sha256(text.encode()).hexdigest()[:8]))
    written += _write_full(library, ids)
    said = _albums(library.database)
    albums_mark = _mark_of(said)
    if said:
        written += write_text(data / "albums.js", _call("albums", said))
    else:
        (data / "albums.js").unlink(missing_ok=True)
    new, people_mark = _write_people(library)
    written += new
    manifest = {
        "version": VERSION,
        "library": library.config.library_id,
        "title": library.root.name,
        "photos": count,
        "pieces": pieces,
        "albums": albums_mark,
        "people": people_mark,
        "full": FULL,
        "small": SMALL.longest,
        "large": LARGE.longest,
    }
    mark = streets.mark(library)
    if mark:
        manifest["streets"] = mark
    written += write_text(data / "manifest.js", _call("manifest", manifest))
    written += _write_page(library, count)
    _tidy(library, {number for number, _ in pieces})
    _unfinished(library).unlink(missing_ok=True)
    return written


def _belonging(database: sqlite3.Connection, ids: set[int]) -> set[int]:
    """The clips of these photos, and the photos of these clips: one is shown by the other."""
    pairs = database.execute("SELECT photo_id, clip_of FROM cx_photo WHERE clip_of IS NOT NULL")
    return {one for pair in pairs if not ids.isdisjoint(pair) for one in pair}


def _unfinished(library: Library) -> Path:
    return library.gallery / "unfinished"


@dataclass
class Changes:
    """The photos that changed, and whether the files are to be written for all: an earlier time was cut
    off, so that others may have changed, or they are of another version."""

    photos: set[int]
    whole: bool

    def __bool__(self) -> bool:
        return self.whole or bool(self.photos)


@contextmanager
def keeping(library: Library) -> Iterator[Changes]:
    """While the photos change: note those that do. The gallery's files follow at the end, also when
    it ends early; and after a power cut, at the end of the next time."""
    people.read(library.root)  # what is wrong with it is said now, not when the work is done
    mark = _unfinished(library)
    changes = Changes(set(), whole=mark.exists() or not _marks(library))
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.touch()
    try:
        yield changes
    finally:
        _write(library, None if changes.whole else changes.photos)


def _call(name: str, *values: Any) -> str:
    said = ",".join(json.dumps(v, ensure_ascii=False, separators=(",", ":")) for v in values)
    return f"qfoto.{name}({said});\n"


def _manifest(library: Library) -> dict[str, Any]:
    """What the manifest said the last time; nothing when it is not there, or of another form."""
    try:
        text = (library.gallery / "data" / "manifest.js").read_text("utf-8")
        said = json.loads(text[len("qfoto.manifest(") : -len(");\n")])
        return dict(said) if said["version"] == VERSION and said["full"] == FULL else {}
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return {}


def _marks(library: Library) -> dict[int, str]:
    """Which pieces there are, and the mark of each, from the last time."""
    return {number: mark for number, mark in _manifest(library).get("pieces", [])}


def _pieces(database: sqlite3.Connection) -> list[tuple[int, int]]:
    return database.execute(
        f"SELECT photo_id / {PIECE}, count(*) FROM cx_photo WHERE {SHOWN} GROUP BY 1 ORDER BY 1"
    ).fetchall()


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


def _many(
    database: sqlite3.Connection, sql: str, first: int, last: int, key: str = "photo_id"
) -> dict[int, list[Any]]:
    """A photo's many values, by photo; `sql` gives (photo_id, value) and ends in WHERE."""
    rows = database.execute(f"{sql} {key} BETWEEN ? AND ? ORDER BY {key}, 2", (first, last))
    return {photo: [row[1:] for row in group] for photo, group in groupby(rows, key=lambda r: r[0])}


KEYWORDS = "SELECT photo_id, keyword FROM cx_photo_keyword JOIN cx_keyword USING (keyword_id) WHERE"
TAGS = "SELECT DISTINCT photo_id, tag_path FROM cx_photo_tag JOIN cx_tag USING (tag_id) WHERE"
# The clips of a Live Photo that are there; nearly always one.
CLIPS = f"SELECT clip_of, file_path FROM cx_photo WHERE {live.THERE} AND"
PEOPLE = "SELECT DISTINCT photo_id, person_name FROM cx_photo_person JOIN cx_person USING (person_id) WHERE"


def _piece(database: sqlite3.Connection, number: int) -> dict[str, Any]:
    first, last = number * PIECE, number * PIECE + PIECE - 1
    keywords = _many(database, KEYWORDS, first, last)
    nested = _many(database, TAGS, first, last)
    people = _many(database, PEOPLE, first, last)
    folders, places, cameras, events, names, paths = (_Numbers() for _ in range(6))
    columns = "name folder date shape place camera event people tags".split()
    piece: dict[str, Any] = {column: [] for column in columns}
    text: list[str] = []
    marks: list[str] = []
    ids: list[list[int]] = []
    who: list[int] = []
    tag: list[int] = []
    videos: list[int] = []
    clips = _many(database, CLIPS, first, last, "clip_of")
    with_clip: list[int] = []
    at: list[int] = []
    long: list[Any] = []
    rows = database.execute(
        "SELECT photo_id, file_path, file_name, original_sha256, media_kind, cx_date_taken, cx_width,"
        " cx_height, cx_country, cx_state_province, cx_city, cx_sublocation, cx_camera_make,"
        " cx_camera_model, cx_event, cx_caption, cx_headline, cx_source, cx_latitude, cx_longitude,"
        " thumbnail_path_override FROM cx_photo LEFT JOIN cx_photo_status USING (photo_id)"
        f" WHERE {SHOWN} AND photo_id BETWEEN ? AND ? ORDER BY photo_id",
        (first, last),
    )
    for row, (photo, path, name, mark, kind, taken, width, height, *said) in enumerate(rows):
        place, camera = tuple(said[0:4]), tuple(said[4:6])
        event, texts, position = said[6], said[7:10], said[10:12]
        if ids and ids[-1][0] + ids[-1][1] == photo:
            ids[-1][1] += 1
        else:
            ids.append([photo, 1])  # a run: the first id, and how many follow one another
        date = date_number(taken)
        piece["name"].append(_short(name, date))
        piece["folder"].append(folders.of(path[: -len(name) - 1]))
        piece["date"].append(date)
        piece["shape"].append(round(1000 * width / height) if width and height else 0)
        piece["place"].append(places.of(place) if any(place) else -1)
        piece["camera"].append(cameras.of(camera) if any(camera) else -1)
        piece["event"].append(events.of(event) if event else -1)
        text.append(_text(*texts))
        marks.append((mark or "").ljust(MARK, "-")[:MARK])
        if kind == "video":
            videos.append(row)
        if photo in clips:
            with_clip.append(row)
        if said[12]:
            long += [row, said[12]]  # a thumbnail that could not have its photo's name
        if position[0] is not None:
            at += [row, round(position[0] * 1e5), round(position[1] * 1e5)]
        named = [names.of(one) for (one,) in people.get(photo, [])]
        piece["people"].append(len(named))
        who += named
        tagged = [paths.of(one) for one in _tags(keywords.get(photo, []), nested.get(photo, []))]
        piece["tags"].append(len(tagged))
        tag += tagged
    return {
        "n": len(marks), "ids": ids, **piece, "text": "\n".join(text), "mark": "".join(marks), "videos": videos, "live": with_clip, "long": long, "at": at, "who": who, "tag": tag,
        "folders": folders.values, "places": places.values, "cameras": cameras.values,
        "events": events.values, "names": names.values, "paths": paths.values,
    }  # fmt: skip


def _text(caption: str | None, *others: str | None) -> str:
    """The caption as it is searched, then a `|` and the headline and source. A caption of signs only
    is a space, so that it is not taken for none."""
    rest = words(" ".join(filter(None, others)))
    return (words(caption or "") or (" " if caption else "")) + (f"|{rest}" if rest else "")


def date_number(taken: str | None) -> int:
    """`2023-07-04T18:30:05` as 20230704183005; what is not known is zeros, and no date is 0."""
    return int(re.sub(r"\D", "", taken)[:14].ljust(14, "0")) if taken else 0


def _short(name: str, date: int) -> str:
    """A name qfoto gave, without the date it repeats: `(2023-07-04) 18-30-05 [042].JPG` as
    `/042].JPG`. No other name can begin with `/`."""
    d = f"{date:014}"
    start = f"({d[:4]}-{d[4:6]}-{d[6:8]}) {d[8:10]}-{d[10:12]}-{d[12:]} ["
    return "/" + name[len(start) :] if name.startswith(start) else name


def _tags(keywords: list[Any], nested: list[Any]) -> list[str]:
    """A photo's tags as paths. Programs that write nested tags often write each level again as a
    keyword; those are one tag here, not two."""
    paths = [path for (path,) in nested]
    levels = {fold(level) for path in paths for level in path.split("|")} if paths else ()
    plain = (keyword.replace("|", "¦") for (keyword,) in keywords)
    return paths + [keyword for keyword in plain if fold(keyword) not in levels]


# Full metadata

ONE = [
    "file_path", "media_kind", "file_size_bytes", "file_modified_at", "added_at", "converted_from",
    "original_sha256", "cx_width", "cx_height", "cx_orientation",
    "cx_date_taken", "cx_date_taken_precision", "cx_date_taken_utc_offset", "cx_caption", "cx_headline",
    "cx_event", "cx_source", "cx_camera_make", "cx_camera_model", "cx_camera_serial_number", "cx_lens_model",
    "cx_software", "cx_aperture", "cx_exposure_seconds", "cx_iso", "cx_sublocation", "cx_city",
    "cx_state_province", "cx_country", "cx_country_code", "cx_latitude", "cx_longitude",
    "cx_altitude_meters", "cx_gps_map_datum", "cx_gps_version",
]  # fmt: skip
CONFLICTS = (
    "SELECT photo_id, field, source_tag, from_sidecar, losing_value FROM cx_value_conflict WHERE"
)
SOURCES = (  # only where sources disagreed: which one was believed
    "SELECT DISTINCT photo_id, field, s.source_tag, s.from_sidecar FROM cx_value_source s"
    " JOIN cx_value_conflict USING (photo_id, field) WHERE"
)
SIDECARS = "SELECT photo_id, file_path FROM cx_sidecar WHERE"
FACES = (
    "SELECT photo_id, region_id, coalesce(person_name, name_as_written), left_edge, top_edge, width,"
    " height FROM cx_face_region LEFT JOIN cx_person USING (person_id) WHERE region_type = 'face' AND"
)


def _write_full(library: Library, ids: set[int] | None) -> int:
    folder = library.gallery / "data" / "full"
    if ids is not None:
        numbers = sorted({i // FULL for i in ids})
    else:
        found = library.database.execute(
            f"SELECT DISTINCT photo_id / {FULL} FROM cx_photo WHERE {SHOWN} ORDER BY 1"
        ).fetchall()
        numbers = [number for (number,) in found]
        there = set(numbers)
        for path in folder.glob("*.js"):
            if int(path.stem) not in there:
                path.unlink()
    written = 0
    for number in numbers:
        photos = _full(library.database, number)
        path = folder / f"{number}.js"
        if photos:
            written += write_text(path, _call("full", number, photos))
        else:
            path.unlink(missing_ok=True)
    return written


def _full(database: sqlite3.Connection, number: int) -> dict[int, dict[str, Any]]:
    first, last = number * FULL, number * FULL + FULL - 1
    keywords = _many(database, KEYWORDS, first, last)
    nested = _many(database, TAGS, first, last)
    people = _many(database, PEOPLE, first, last)
    conflicts = _many(database, CONFLICTS, first, last)
    sources = _many(database, SOURCES, first, last)
    sidecars = _many(database, SIDECARS, first, last)
    faces = _many(database, FACES, first, last)
    clips = _many(database, CLIPS, first, last, "clip_of")
    photos: dict[int, dict[str, Any]] = {}
    for photo, *values in database.execute(
        f"SELECT photo_id, {', '.join(ONE)} FROM cx_photo WHERE {SHOWN} AND photo_id BETWEEN ? AND ?"
        " ORDER BY photo_id",
        (first, last),
    ):
        said = {name: value for name, value in zip(ONE, values) if value is not None}
        said["people"] = [name for (name,) in people.get(photo, [])]
        said["tags"] = _tags(keywords.get(photo, []), nested.get(photo, []))
        said["conflicts"] = conflicts.get(photo, [])
        said["sources"] = {field: (tag, beside) for field, tag, beside in sources.get(photo, [])}
        said["sidecars"] = [path for (path,) in sidecars.get(photo, [])]
        said["clip"] = next((path for (path,) in clips.get(photo, [])), "")
        said["faces"] = [
            [name, *(round(side, 4) for side in place)] for _, name, *place in faces.get(photo, [])
        ]
        photos[photo] = {name: value for name, value in said.items() if value not in ([], {}, "")}
    return photos


# People


def _write_people(library: Library) -> tuple[int, str | None]:
    """What `people.yaml` says of the people in these photos, for the page: how many files were
    written, and its mark."""
    path = library.gallery / "data" / "people.js"
    try:
        said = people.read(library.root)
    except QfotoError:  # spoiled since the work began: the page keeps what it has
        return 0, _manifest(library).get("people")
    named = {
        people.same(name)
        for (name,) in library.database.execute("SELECT person_name FROM cx_person")
    }
    known = [
        {"name": one.name, "names": one.names, "link": one.link}
        for one in said.people
        if not named.isdisjoint(one.keys)
    ]
    if not known and not said.back:
        path.unlink(missing_ok=True)
        return 0, None
    back = {"name": said.back.name, "link": said.back.link} if said.back else None
    text = _call("people", {"back": back, "people": known})
    return write_text(path, text), hashlib.sha256(text.encode()).hexdigest()[:8]


# The page


def all_albums(library: Library) -> tuple[list[dict[str, Any]], str | None]:
    """The smart albums and albums as the page has them, and their mark in the manifest."""
    said = _albums(library.database)
    return said, _mark_of(said)


def _mark_of(said: list[dict[str, Any]]) -> str | None:
    return hashlib.sha256(_call("albums", said).encode()).hexdigest()[:8] if said else None


def _albums(database: sqlite3.Connection) -> list[dict[str, Any]]:
    """The smart albums and albums, as the page has them: photos by their number."""
    hidden = {
        id for (id,) in database.execute(f"SELECT photo_id FROM cx_photo WHERE NOT ({SHOWN})")
    }

    def said(entry: albums.Entry) -> dict[str, Any]:
        one: dict[str, Any] = {"kind": entry.kind, "id": entry.id, "name": entry.name}
        if entry.about:
            one["about"] = entry.about
        if entry.kind == "smart":
            one["query"] = entry.query
        elif entry.kind == "album":
            one["photos"] = [photo for photo in entry.photos if photo not in hidden]
        else:
            one["holds"] = [said(inside) for inside in entry.holds]
        return one

    return [said(entry) for entry in albums.read(database)]


def _write_page(library: Library, count: int) -> int:
    """`index.html` and the scripts it runs, which are copied into the library whole; and the note
    that says what the folder is."""
    app = library.gallery / "app"
    written = _copy_world(app / "world", resources.files("qfoto") / "gallery" / "world")
    for name, content in FILES.items():
        if name != "index.html":
            written += write_bytes(app / name, content)
    month = MONTHS[library.config.month_language][6]
    example = f"2023/{month}" if library.config.tree_style == "simple" else f"2023/7 - {month}"
    title = library.root.name or "Photos"
    scripts = "\n".join(f'<script src=".qfoto/gallery/app/{s}.js"></script>' for s in SCRIPTS)
    page = FILES["index.html"].decode("utf-8")
    for name, text in {
        "title": html.escape(title),
        "count": "one photo" if count == 1 else f"{count:,} photos and videos",
        "example": example,
        "scripts": scripts,
    }.items():
        page = page.replace("{{" + name + "}}", text)
    path = library.root / "index.html"
    if path.exists() and not _ours(path):
        path = library.root / "qfoto.html"  # someone's own page keeps its name
    note = library.folder / "README.txt"
    if not note.exists():  # (its owner may have added to it)
        text = (resources.files("qfoto") / "data" / "README.txt").read_text("utf-8")
        written += write_text(
            note, text.replace("{{title}}", title).replace("{{example}}", example)
        )
    return written + write_text(path, page)


def _ours(path: Path) -> bool:
    return 'name="generator" content="qfoto"' in path.read_text("utf-8", "replace")


def page(root: Path) -> Path | None:
    """Where a library's gallery is; None when it has none yet."""
    for path in (root / "index.html", root / "qfoto.html"):
        if path.is_file() and _ours(path):
            return path
    return None


def _copy_world(to: Path, source: Any) -> int:
    """The map: some 260 files, which `world.js`, the last to be copied, tells apart from others."""
    last = (source / "world.js").read_bytes()
    if (to / "world.js").is_file() and (to / "world.js").read_bytes() == last:
        return 0
    if to.exists():
        shutil.rmtree(to)
    written = 0
    for item in source.iterdir():
        if item.name.endswith(".js") and item.name != "world.js":
            written += write_bytes(to / item.name, item.read_bytes())
    return written + write_bytes(to / "world.js", last)


def _tidy(library: Library, pieces: set[int]) -> None:
    """Remove the pieces no photo is in any more."""
    for path in (library.gallery / "data").glob("photos-*.js"):
        if int(path.stem.split("-")[1]) not in pieces:
            path.unlink()
