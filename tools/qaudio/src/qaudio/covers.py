"""The covers of recordings and albums, in two sizes, each different picture once (Rules, section 10)."""

from __future__ import annotations

import hashlib
import io
import os
import sqlite3
import unicodedata
import warnings
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable, Iterable, Mapping, Sequence

from PIL import Image, ImageOps

from qaudio import raw, reading, sound
from qaudio.files import write_bytes
from qaudio.filing import together
from qaudio.parallel import Workers
from qaudio.reading import Cancelled, Progress, never
from qaudio.rows import modified_at
from qaudio.source import NAMED
from qaudio.vault import Vault

SIZES = {"s": 320, "l": 1000}  # pixels on the longer side
PIECE = 8  # pictures a worker makes at a time
BROWSERS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}  # what all of them show
Pictures = Mapping[str, Path]  # by the folder, from the vault: the picture in it
_Known = tuple[str, int, str, str | None]  # a picture's path, size and time, and its name


def best(pictures: Iterable[Path]) -> dict[Path, Path]:
    """Of several pictures in a folder, the largest."""
    found: dict[Path, tuple[int, Path]] = {}
    for path in pictures:
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if path.parent not in found or size > found[path.parent][0]:
            found[path.parent] = size, path
    return {folder: path for folder, (_size, path) in found.items()}


def beside(folders: Iterable[Path]) -> dict[Path, Path]:
    """The pictures in these folders."""
    found = []
    for folder in folders:
        try:
            found += [folder / one for one in os.listdir(folder) if NAMED.fullmatch(one)]
        except OSError:
            pass
    return best(found)


@dataclass(frozen=True)
class Task:
    """A picture to be made: that in an audio file, or one that is a file itself."""

    path: str
    mark: str | None  # None: a file of its own
    to: str


def keep(
    vault: Vault,
    workers: Workers,
    changed: set[int],
    pictures: Iterable[Path] | None = None,
    everywhere: bool = False,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> bool:
    """Give every recording and every album its cover; whether it came to its end. `pictures`: all that lie
    beside recordings; without them, those beside the recordings that changed, or `everywhere`, are looked for.
    """
    ask, root = vault.database.execute, vault.root
    rows = ask(
        "SELECT recording_id, file_path, release_id, cover_in_file, cover FROM cx_recording WHERE missing_since IS NULL"
    ).fetchall()
    by_folder: dict[str, set[int | None]] = defaultdict(set)  # the albums in each
    for _number, path, release, _own, _cover in rows:
        for one in _folders(path):
            by_folder[one].add(release)
    if pictures is None:
        near = {
            one
            for number, path, *_ in rows
            if everywhere or number in changed
            for one in _folders(path)
        }
        there = beside(root / one for one in near)
    else:
        near = set(by_folder)
        there = best(pictures)
    said = {_stored(folder, root): path for folder, path in there.items()}
    # A picture beside the songs of several albums is the cover of none.
    chosen = {folder: path for folder, path in said.items() if len(by_folder.get(folder, ())) == 1}
    known: dict[str, _Known] = {
        folder: (path, size, modified, cover)
        for folder, path, size, modified, cover in ask(
            "SELECT folder, file_path, file_size_bytes, file_modified_at, cover FROM cx_picture"
        )
    }
    have = in_both_sizes(vault)
    tasks = _tasks(vault, rows, chosen, known, have)
    done = 0
    for piece, made in workers.in_order(
        lambda some: (some, reading.one_by_one(workers, make, [one for *_, one in some], lambda one: None)),
        reading.pieces(tasks, PIECE), cancelled,
    ):  # fmt: skip
        with vault.database:
            for (folder, now, task), name in zip(piece, made):
                if name:
                    have.add(name)
                elif name is None and task.mark is not None:  # what is in the file is no picture
                    ask(
                        "UPDATE cx_recording SET cover_in_file = NULL WHERE cover_in_file = ?",
                        (task.mark,),
                    )
                if folder is not None and name != "":
                    known[folder] = *now, name
                    ask(
                        "INSERT OR REPLACE INTO cx_picture VALUES (?, ?, ?, ?, ?)",
                        (folder, *known[folder]),
                    )
        done += len(piece)
        if progress is not None:
            progress("making covers", len(tasks), done, piece[-1][2].path)
    gone = {
        one
        for one in known
        if one in near and one not in chosen or pictures is not None and one not in near
    }
    with vault.database:
        for folder in gone:
            ask("DELETE FROM cx_picture WHERE folder = ?", (folder,))
        _give(
            vault.database,
            {one: known[one][3] for one in known if one not in gone},
            have,
            changed,
        )
        if done == len(tasks):
            _tidy(vault, have)
    return done == len(tasks)


def _folders(path: str) -> list[str]:
    """Where the cover of a recording may lie: in its folder, or in that of the album when it is a disc's."""
    parent = PurePosixPath(path).parent
    return list(dict.fromkeys((parent.as_posix(), together(parent))))


def _stored(path: Path, root: Path) -> str:
    """A path as the database has it."""
    text = path.relative_to(root).as_posix()
    plain = unicodedata.normalize("NFC", text)
    return plain if plain == text or (root / plain).exists() else text


def in_both_sizes(vault: Vault) -> set[str]:
    """The pictures there are in both sizes."""
    there = (
        Counter(one.name[:16] for one in vault.covers.glob("*-?.jpg"))
        if vault.covers.is_dir()
        else Counter()
    )
    return {mark for mark, count in there.items() if count == len(SIZES)}


def _tasks(vault: Vault, rows: Sequence[tuple[int, str, int | None, str | None, str | None]], chosen: Pictures,
           known: Mapping[str, _Known], have: set[str]) -> list[tuple[str | None, tuple[str, int, str], Task]]:  # fmt: skip
    """What is to be made: one file for each picture; and the pictures beside that are new or changed, with
    the folder of each, and what it is now."""
    to = str(vault.covers)
    wanted: dict[str, Task] = {}
    alone: set[str] = set()  # folders with a recording that has no cover of its own
    for _number, path, _release, own, _cover in rows:
        if own is None:
            alone.update(_folders(path))
        elif own not in have:
            wanted.setdefault(own, Task(str(vault.root / path), own, to))
    tasks: list[tuple[str | None, tuple[str, int, str], Task]] = [
        (None, ("", 0, ""), one) for one in wanted.values()
    ]
    for folder, picture in chosen.items():
        if folder in alone:
            try:
                stat = picture.stat()
            except OSError:
                continue
            now = _stored(picture, vault.root), stat.st_size, modified_at(stat.st_mtime_ns)
            before = known.get(folder)
            if (
                before is None
                or before[:3] != now
                or before[3] is not None
                and before[3] not in have
            ):
                tasks.append((folder, now, Task(str(picture), None, to)))
    return tasks


def _give(
    database: sqlite3.Connection,
    beside: Mapping[str, str | None],
    have: set[str],
    changed: set[int],
) -> None:
    """Every recording its cover, and every album that which most of its songs have."""
    ask = database.execute
    looked_up: dict[int, str | None] = dict(
        ask("SELECT release_id, picture FROM cx_portrait WHERE release_id IS NOT NULL").fetchall()
    )
    most: dict[int, Counter[str]] = defaultdict(Counter)
    for number, path, release, own, before in ask(
        "SELECT recording_id, file_path, release_id, cover_in_file, cover FROM cx_recording WHERE missing_since IS NULL"
        " ORDER BY cx_disc_number, cx_track_number, recording_id"
    ).fetchall():
        cover = own or next(filter(None, map(beside.get, _folders(path))), None)
        cover = cover or looked_up.get(release)
        cover = cover if cover in have else None
        if cover != before:
            ask("UPDATE cx_recording SET cover = ? WHERE recording_id = ?", (cover, number))
            changed.add(number)
        if cover and release is not None:
            most[release][cover] += 1
    shown = (
        "SELECT 1 FROM cx_recording r WHERE r.release_id = a.release_id AND missing_since IS NULL"
    )
    for release, before in ask(
        f"SELECT release_id, cover FROM cx_release a WHERE EXISTS ({shown})"
    ).fetchall():
        cover = max(
            most[release], key=most[release].__getitem__, default=None
        )  # (of several, the first)
        if cover != before:
            ask("UPDATE cx_release SET cover = ? WHERE release_id = ?", (cover, release))
    _stand_for_shows(ask)


def _stand_for_shows(ask: Callable[..., sqlite3.Cursor]) -> None:
    """Every show the picture that most of its episodes have; of several, that of the first by date and title."""
    now: dict[int, str] = {}
    for show, cover in ask(
        "SELECT show_id, cover FROM (SELECT show_id, cover, count(*) AS many, min(coalesce(cx_date, '~') || ' ' || coalesce(cx_title, file_name))"
        " AS first FROM cx_recording WHERE show_id IS NOT NULL AND cover IS NOT NULL AND missing_since IS NULL GROUP BY 1, 2)"
        " ORDER BY show_id, many DESC, first"
    ).fetchall():
        now.setdefault(show, cover)
    before = ask(
        "SELECT DISTINCT name_id, n.cover FROM cx_name n JOIN cx_recording ON show_id = name_id"
    ).fetchall()
    for show, cover in before:
        if cover != now.get(show):
            ask("UPDATE cx_name SET cover = ? WHERE name_id = ?", (now.get(show), show))


def _tidy(vault: Vault, have: set[str]) -> None:
    """Remove the pictures that belong to nothing any more."""
    used = {
        mark for (mark,) in vault.database.execute(
            "SELECT cover FROM cx_recording UNION SELECT cover_in_file FROM cx_recording UNION SELECT cover FROM cx_release"
            " UNION SELECT cover FROM cx_picture UNION SELECT picture FROM cx_portrait UNION SELECT cover FROM cx_name"
        )
    }  # fmt: skip
    for mark in have - used:
        for size in SIZES:
            (vault.covers / f"{mark}-{size}.jpg").unlink(missing_ok=True)


# --- in the workers' processes ---


def make(tasks: Sequence[Task]) -> list[str | None]:
    """The two sizes of each picture; its name, None when it is none, or nothing when it cannot be opened now."""
    done: list[str | None] = []
    for task in tasks:
        try:
            done.append(put(_picture(task), Path(task.to)))
        except OSError:
            done.append("")
    return done


def _picture(task: Task) -> bytes:
    path = Path(task.path)
    if task.mark is None:
        return path.read_bytes()
    said = sound.look(path)
    return (raw.read(path, said).cover if said else None) or b""


def mark(picture: bytes) -> str:
    """The name of a picture."""
    return hashlib.sha256(picture).hexdigest()[:16]


def put(picture: bytes, to: Path) -> str | None:
    """Write a picture in its two sizes into a folder; its name, or None when it cannot be read."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # (what is far too large is an error, not a warning)
            image: Image.Image = Image.open(io.BytesIO(picture))
            image.thumbnail((SIZES["l"], SIZES["l"]))
            image = _plain(ImageOps.exif_transpose(image))
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    name = mark(picture)
    for size in ("l", "s"):
        image.thumbnail((SIZES[size], SIZES[size]))
        out = io.BytesIO()
        image.save(out, "JPEG", quality=85, optimize=True)
        write_bytes(to / f"{name}-{size}.jpg", out.getvalue())
    return name


def given(content: bytes) -> tuple[bytes, str] | None:
    """A picture that a person gives, and the ending of its file: as it is when every browser shows it, else as a JPEG.
    None: it cannot be read as one."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            image: Image.Image = Image.open(io.BytesIO(content))
            image.load()  # (all of it: a file may be cut off)
            if ending := BROWSERS.get(image.format or ""):
                return content, ending
            image = _plain(ImageOps.exif_transpose(image))
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    out = io.BytesIO()
    image.save(out, "JPEG", quality=92)
    return out.getvalue(), ".jpg"


def _plain(image: Image.Image) -> Image.Image:
    """In plain colours; what can be seen through is white."""
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        image = image.convert("RGBA")
        white = Image.new("RGBA", image.size, (255, 255, 255, 255))
        image = Image.alpha_composite(white, image)
    return image.convert("RGB")
