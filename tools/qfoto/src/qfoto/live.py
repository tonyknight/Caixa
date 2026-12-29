"""A Live Photo and its clip (Rules, section 5): with a photo, some phones take a video of three
seconds, which is no video of its own. Its row says whose clip it is, and it is in no list and no count
while that photo is there.

A clip is known by the mark the phone wrote into both. Where one of them has lost it, to an export or
an editor, both must have come under one name and at one time, and the clip must be short. In doubt it
is a video.
"""

from __future__ import annotations

import json
import os
import sqlite3
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import islice
from pathlib import Path
from typing import Callable, Collection, Iterable, Iterator

from qfoto import metadata
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool
from qfoto.files import write_text
from qfoto.library import Library
from qfoto.metadata import Reading, Tags
from qfoto.parallel import Workers

LONGEST = 4.0  # seconds: of a clip without a mark, and between its time and its photo's
FILE = "clips.json"
BATCH = 50  # files a worker reads at a time

THERE = "missing_since IS NULL AND trashed_at IS NULL"
# A video that is the clip of a photo that is there. (Of one that is gone, it is a video again.)
CLIP = (
    "EXISTS (SELECT 1 FROM cx_photo AS photo WHERE photo.photo_id = cx_photo.clip_of"
    " AND photo.missing_since IS NULL AND photo.trashed_at IS NULL)"
)


@dataclass(frozen=True)
class Said:
    """What tells a photo and its clip."""

    photo_id: int
    mark: str | None
    taken: str | None  # as in `cx_date_taken`
    offset: str | None
    seconds: float | None = None  # of a video


def of(says: Reading, photo_id: int) -> Said:
    """The same, of a file that was read just now."""
    taken, offset = (says.date.text, says.date.offset) if says.date else (None, None)
    return Said(photo_id, says.live_photo_mark, taken, offset, says.seconds)


def alike(photo: Said, clip: Said) -> bool:
    """Whether a video that has a photo's name is its clip."""
    if photo.mark and clip.mark:
        return photo.mark == clip.mark
    if clip.seconds is None or clip.seconds > LONGEST:
        return False
    ours, its = _moment(photo.taken), _moment(clip.taken)
    if ours is None or its is None:
        return False
    if photo.offset and clip.offset:
        ours, its = ours - _east(photo.offset), its - _east(clip.offset)
    return abs(ours - its) <= LONGEST


def _moment(taken: str | None) -> float | None:
    """A time as a number of seconds, when it is known to the second."""
    if taken is None or len(taken) < len("2023-07-04T18:30:05"):
        return None
    return datetime.fromisoformat(taken).replace(tzinfo=timezone.utc).timestamp()


def _east(offset: str) -> int:
    hours, minutes = int(offset[1:3]), int(offset[4:6])
    return (hours * 3600 + minutes * 60) * (-1 if offset[0] == "-" else 1)


SAID = "photo_id, live_photo_mark, cx_date_taken, cx_date_taken_utc_offset, video_seconds"


def said(database: sqlite3.Connection, photo_id: int) -> Said:
    """What the database knows of a photo or video."""
    ask = f"SELECT {SAID} FROM cx_photo WHERE photo_id = ?"
    return Said(*database.execute(ask, (photo_id,)).fetchone())


def owners(database: sqlite3.Connection) -> dict[str, int]:
    """The photo of each mark; of several, such as an edited one beside its original, the first."""
    return dict(
        database.execute(
            "SELECT live_photo_mark, min(photo_id) FROM cx_photo WHERE media_kind = 'photo'"
            f" AND live_photo_mark IS NOT NULL AND {THERE} GROUP BY live_photo_mark"
        ).fetchall()
    )


def give(database: sqlite3.Connection, clip: int, photo: int) -> bool:
    """Say whose clip a video is, and whether that is new."""
    ask = "UPDATE cx_photo SET clip_of = ? WHERE photo_id = ? AND clip_of IS NOT ?"
    return database.execute(ask, (photo, clip, photo)).rowcount > 0


def tie(
    library: Library,
    among: Collection[int] = (),
    *,
    workers: int | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> set[int]:
    """Give each photo its clip: by the mark; and those `among`, new in the library's own folders, by
    their name too. Says which photos and videos are new to each other."""
    _learn(library, workers, cancelled)
    database = library.database
    new: list[tuple[int, int]] = []
    owner = owners(database)
    theirs = {photo: mark for mark, photo in owner.items()}
    for clip, mark, photo in database.execute(
        "SELECT photo_id, live_photo_mark, clip_of FROM cx_photo"
        f" WHERE media_kind = 'video' AND live_photo_mark IS NOT NULL AND {THERE}"
    ):
        if mark in owner and photo != owner[mark] and theirs.get(photo) != mark:
            new.append((clip, owner[mark]))
    known = {clip for clip, _ in new}
    new += [(clip, photo) for clip, photo in _by_name(database, among) if clip not in known]
    with database:
        for clip, photo in new:
            give(database, clip, photo)
    return {one for pair in new for one in pair}


def name_of(path: str) -> str:
    """What a photo and its clip have in common, where a person put both: `Trip/IMG_0001`."""
    return os.path.splitext(path)[0].casefold()


def by_name(database: sqlite3.Connection) -> dict[str, list[int]]:
    """The photos that are there, by that."""
    found: dict[str, list[int]] = defaultdict(list)
    for photo_id, path in database.execute(
        f"SELECT photo_id, file_path FROM cx_photo WHERE media_kind = 'photo' AND {THERE}"
    ):
        found[name_of(path)].append(photo_id)
    return found


def _by_name(database: sqlite3.Connection, among: Collection[int]) -> Iterator[tuple[int, int]]:
    """Clips beside their photo, where a person put both. One name for two photos is a doubt."""
    if not among:
        return
    wanted = set(among)
    photos = by_name(database)
    for video, path in database.execute(
        "SELECT photo_id, file_path FROM cx_photo"
        f" WHERE media_kind = 'video' AND clip_of IS NULL AND {THERE}"
    ).fetchall():
        same = photos.get(name_of(path), [])
        if len(same) == 1 and (video in wanted or same[0] in wanted):
            if alike(said(database, same[0]), said(database, video)):
                yield video, same[0]


# --- libraries from before clips were known ---


def _learn(library: Library, workers: int | None, cancelled: Callable[[], bool]) -> None:
    """Read the mark and the length where they have not been looked for: of the videos, and then of the
    photos taken about when a short or marked one was. The others can have no clip here."""
    ask = library.database.execute
    unread = (
        "SELECT photo_id, file_path{} FROM cx_photo JOIN cx_photo_status USING (photo_id)"
        " WHERE live_photo_read = 0 AND media_kind = '{}' AND missing_since IS NULL"
    )
    _read(library, ask(unread.format("", "video")).fetchall(), workers, cancelled)
    moments = sorted(
        moment
        for (taken,) in ask(
            "SELECT cx_date_taken FROM cx_photo WHERE media_kind = 'video' AND clip_of IS NULL"
            f" AND (live_photo_mark IS NOT NULL OR video_seconds <= {LONGEST})"
        )
        if (moment := _moment(taken)) is not None
    )

    def near(taken: str | None) -> bool:
        moment = _moment(taken)
        if moment is None:
            return False
        at = bisect_left(moments, moment - LONGEST)
        return at < len(moments) and moments[at] <= moment + LONGEST

    if moments:
        photos = ask(unread.format(", cx_date_taken", "photo")).fetchall()
        _read(
            library, [(id, path) for id, path, taken in photos if near(taken)], workers, cancelled
        )


def _read(
    library: Library,
    files: list[tuple[int, str]],
    workers: int | None,
    cancelled: Callable[[], bool],
) -> None:
    if not files:
        return
    remaining = iter(files)
    batches = iter(lambda: list(islice(remaining, BATCH)), [])
    with Workers(workers) as pool:
        pool.expect(len(files))

        def look(some: list[tuple[int, str]]) -> list[tuple[int, str | None, float | None]]:
            return pool.do(_look, some, library.root)

        for found in pool.in_order(look, batches, cancelled):
            with library.database as database:
                for photo_id, mark, seconds in found:
                    database.execute(
                        "UPDATE cx_photo SET live_photo_mark = ?, video_seconds = ? WHERE photo_id = ?",
                        (mark, seconds, photo_id),
                    )
                    database.execute(
                        "UPDATE cx_photo_status SET live_photo_read = 1 WHERE photo_id = ?",
                        (photo_id,),
                    )


def _look(
    some: list[tuple[int, str]], root: Path, tool: Exiftool
) -> list[tuple[int, str | None, float | None]]:
    """In a worker's process: the mark and the length of a few files. One that is not there waits."""
    there = [(photo_id, root / path) for photo_id, path in some if (root / path).is_file()]
    read = map(Tags, tool.read([path for _, path in there]))
    return [
        (photo_id, metadata.live_photo_mark(one), metadata.seconds_of(one))
        for (photo_id, _), one in zip(there, read)
    ]


# --- for a rebuild ---


def _path(library: Library) -> Path:
    return library.database_path.with_name(FILE)


def save(library: Library) -> None:
    """Write down the clips whose files do not say whose they are, by both original fingerprints."""
    lines = [
        json.dumps(row)
        for row in library.database.execute(
            "SELECT clip.original_sha256, photo.original_sha256 FROM cx_photo AS clip"
            " JOIN cx_photo AS photo ON photo.photo_id = clip.clip_of"
            " WHERE clip.live_photo_mark IS NULL OR photo.live_photo_mark IS NOT clip.live_photo_mark"
            " ORDER BY clip.file_path"
        )
    ]
    path = _path(library)
    if lines or path.exists():
        write_text(path, "[\n" + ",\n".join(lines) + "\n]\n")


def load(library: Library) -> list[tuple[str, str]]:
    """One that cannot be read is an error: a rebuild must not lose it."""
    path = _path(library)
    try:
        return [(str(clip), str(photo)) for clip, photo in json.loads(path.read_text("utf-8"))]
    except FileNotFoundError:
        return []
    except (ValueError, TypeError) as error:
        raise QfotoError(
            f"{path} cannot be read ({error}). It says which videos are the clips of Live Photos. To go"
            " on without it, move it away."
        ) from error


def restore(library: Library, lines: Iterable[tuple[str, str]]) -> None:
    """Put into a new database what the file said."""
    database = library.database
    at: dict[tuple[str, str], int] = {}
    for original, kind, photo_id in database.execute(
        "SELECT original_sha256, media_kind, photo_id FROM cx_photo ORDER BY photo_id DESC"
    ):
        at[original, kind] = photo_id
    with database:
        for clip, photo in lines:
            if (clip, "video") in at and (photo, "photo") in at:
                give(database, at[clip, "video"], at[photo, "photo"])
