"""A whole library into another folder, as it is: photos, albums, thumbnails, faces and maps.

Every file is copied, checked against its original and given its times, by which qfoto knows that a photo
is as it was: nothing is read again. The settings go last, and with them the copy is a library, so one
that was stopped is not taken for one, and the same call goes on from there. A move on the same disk
renames the folder; to another, each original is deleted at the end, once its copy has been checked.

Hidden files outside `.qfoto` stay where they are: qfoto looks at none.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from typing import Callable

from qfoto import database
from qfoto.errors import QfotoError
from qfoto.files import size_in_words, write_text
from qfoto.intake import FULL, INCOMING, hash_of
from qfoto.library import COPIED, FOLDER, Library
from qfoto.lock import Lock
from qfoto.parallel import Workers
from qfoto.scan import scan

SETTINGS = f"{FOLDER}/library.yaml"
DATABASE = f"{FOLDER}/data/qfoto.db"
MOMENTARY = {"lock", COPIED, ".DS_Store"}  # of .qfoto

Progress = Callable[[int, int, str], None]


@dataclass
class Copied:
    """What came, or would. Paths are from the Master Folder."""

    files: int = 0  # all of them, thumbnails and maps too
    bytes: int = 0
    needed: int = 0  # bytes of room it still takes; none when the folder is renamed
    free: int = 0
    renamed: bool = False  # the folder was moved as one
    failed: list[tuple[str, str]] = field(default_factory=list)  # which, and why
    originals_removed: int = 0
    stopped: bool = False


def copy_library(
    source: Path,
    root: Path,
    *,
    move: bool = False,
    dry_run: bool = False,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Copied:
    """Bring the library in `source` to `root`, which has nothing in it but an earlier try."""
    source, root = source.resolve(), root.resolve()
    with Library.open(source, read_only=True):
        pass  # it is one, of a version that can be read
    if source == root or source in root.parents or root in source.parents:
        raise QfotoError(f"{root} and {source} are one inside the other.")
    earlier = _earlier(root)
    lock = _lock(source)
    try:
        names = _names(source)
        sizes = {name: (source / name).stat().st_size for name in names}
        done = Copied(files=len(names), bytes=sum(sizes.values()))
        above = _above(root)
        done.renamed = move and earlier is None and _same_disk(source, above)
        done.free = shutil.disk_usage(above).free
        if not done.renamed:
            there = {name for name in names if _is_there(source / name, root / name)}
            done.needed = sum(size for name, size in sizes.items() if name not in there)
        if dry_run:
            return done
        if done.needed > done.free:
            raise QfotoError(
                "There is not enough room for this qfoto library: it needs"
                f" {size_in_words(done.needed)}, and {above} has {size_in_words(done.free)} free."
                + (
                    " To move it there needs none, as both are on the same disk."
                    if not move and earlier is None and _same_disk(source, above)
                    else ""
                )
            )
        if done.renamed:
            _release(lock)
            lock = None
            try:
                _rename(source, root)
            except OSError:  # they looked like one disk and are not
                done.renamed = False
                lock = _lock(source)
        if not done.renamed:
            _Copying(source, root, names, done).run(earlier or [], workers, progress, cancelled)
        if done.stopped:
            return done
        checked = {} if done.renamed else _checked(source, root, names)
        with Library.open(root) as library:  # (nothing to read, unless a photo was not known yet)
            report = scan(library, workers=workers, progress=progress, cancelled=cancelled)
        if move and not done.renamed and not report.stopped:
            _remove(source, names, checked, done)
        done.stopped = report.stopped
        return done
    finally:
        _release(lock)


class _Copying:
    def __init__(self, source: Path, root: Path, names: list[str], done: Copied) -> None:
        self.source, self.root, self.names, self.done = source, root, names, done
        self.incoming = root / FOLDER / INCOMING
        self.numbers = count(1)

    def run(
        self,
        earlier: list[str],
        workers: int | None,
        progress: Progress | None,
        cancelled: Callable[[], bool],
    ) -> None:
        shutil.rmtree(self.incoming, ignore_errors=True)
        self.incoming.mkdir(parents=True)
        for name in set(earlier) - set(self.names):  # gone from the library since the earlier try
            (self.root / name).unlink(missing_ok=True)
        write_text(
            self.root / FOLDER / COPIED,
            json.dumps(self.names, ensure_ascii=False, separators=(",", ":")),
        )
        total, last = len(self.names), {SETTINGS, DATABASE}
        many = [name for name in self.names if name not in last]
        came = 0
        try:
            with Workers(workers) as pool:
                for name, why in pool.in_order(self._copy, many, cancelled):
                    came += 1
                    if why:
                        self.done.failed.append((name, why))
                    if progress is not None:
                        progress(came, total, name)
            self.done.stopped = came < len(many)
            if self.done.stopped:
                return
            self._copy_database()
            _, why = self._copy(SETTINGS)
            if why:
                raise QfotoError(f"The library's settings could not be copied: {why}")
            if progress is not None:
                progress(total, total, SETTINGS)
        finally:
            shutil.rmtree(self.incoming, ignore_errors=True)

    def _copy(self, name: str) -> tuple[str, str]:
        """Copy one file and check the copy; says why it could not be."""
        original, place = self.source / name, self.root / name
        if _is_there(original, place):  # an earlier try took it, and had checked it
            return name, ""
        part = self.incoming / f"{os.getpid()}-{next(self.numbers)}"
        try:
            before = original.stat()
            digest = hashlib.sha256()
            with original.open("rb") as read, part.open("wb") as written:
                while piece := read.read(1 << 20):
                    digest.update(piece)
                    written.write(piece)
            shutil.copystat(original, part)
            after = original.stat()
            if hash_of(part) != digest.hexdigest():
                return name, "the copy was not the same as the original"
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                return name, "it changed while it was being copied"
            place.parent.mkdir(parents=True, exist_ok=True)
            os.replace(part, place)
        except OSError as error:
            if error.errno in FULL:
                raise QfotoError(
                    f"{self.root} cannot take any more: {error.strerror}. Make room, then run the"
                    " same again: it goes on from here."
                ) from error
            return name, error.strerror or str(error)
        finally:
            part.unlink(missing_ok=True)
        return name, ""

    def _copy_database(self) -> None:
        """Whole, whatever SQLite still keeps beside it."""
        part, place = self.incoming / "qfoto.db", self.root / DATABASE
        with closing(database.open_to_look(self.source / DATABASE)) as old:
            with closing(sqlite3.connect(part)) as new:
                old.backup(new)
        place.parent.mkdir(parents=True, exist_ok=True)
        os.replace(part, place)


def _earlier(root: Path) -> list[str] | None:
    """The files of an earlier try that was stopped; refuses a folder that has something else."""
    if Library.exists(root):
        raise QfotoError(f"There is already a qfoto library in {root}.")
    names = copied(root)
    if names is None and root.exists():
        if not root.is_dir() or set(os.listdir(root)) - {".DS_Store"}:
            raise QfotoError(f"{root} has something in it already.")
    return names


def copied(root: Path) -> list[str] | None:
    """The files that came with a library that was copied whole; None when it was not."""
    try:
        return [str(one) for one in json.loads((root / FOLDER / COPIED).read_text("utf-8"))]
    except (OSError, ValueError):
        return None


def _names(source: Path) -> list[str]:
    """Every file of a library, the photos first and the settings last."""
    names = []
    for folder, folders, files in os.walk(source):
        at = Path(folder)
        inside = at.relative_to(source).parts[:1] == (FOLDER,)
        if at == source:
            folders[:] = [one for one in folders if one == FOLDER or not one.startswith(".")]
        elif inside:
            folders[:] = [one for one in folders if not (at.name == FOLDER and one == INCOMING)]
        else:
            folders[:] = [one for one in folders if not one.startswith(".")]
        for name in files:
            if name.startswith(".") or (inside and name in MOMENTARY):
                continue
            if inside and at.name == "data" and name.startswith("qfoto.") and name != "qfoto.db":
                continue  # what SQLite keeps beside the database, or a rebuild that was stopped
            if (at / name).is_file():
                names.append((at / name).relative_to(source).as_posix())
    return sorted(names, key=lambda one: (one == SETTINGS, one.startswith(f"{FOLDER}/"), one))


def _is_there(original: Path, place: Path) -> bool:
    """Whether a file has its copy. It was put in its place only once it had been checked."""
    try:
        return _what(original) == _what(place)
    except OSError:
        return False


def _checked(source: Path, root: Path, names: list[str]) -> dict[str, tuple[int, int]]:
    """The files that have their copy, and what they are now."""
    there = [name for name in names if _is_there(source / name, root / name)]
    return {name: _what(source / name) for name in there}


def _what(file: Path) -> tuple[int, int]:
    said = file.stat()
    return said.st_size, said.st_mtime_ns


def _remove(
    source: Path, names: list[str], checked: dict[str, tuple[int, int]], done: Copied
) -> None:
    """The copies are checked: the originals may go, but for one that changed since, or failed."""
    failed = {name for name, _ in done.failed}
    folders = set()
    for name in names:
        if name in failed:
            continue
        ours = name.startswith(f"{FOLDER}/")
        if ours and failed:
            continue  # what is left there is still a library
        if ours or (name in checked and _what(source / name) == checked[name]):
            (source / name).unlink()
            done.originals_removed += not ours
            folders.add((source / name).parent)
    if not failed:
        shutil.rmtree(source / FOLDER, ignore_errors=True)
    for folder in sorted(folders, key=lambda one: len(one.parts), reverse=True):
        tidy(folder, source.parent)


def tidy(folder: Path, stop: Path) -> None:
    """Remove a folder that has nothing left in it, and those above it, up to `stop`."""
    while folder != stop and folder.is_dir() and set(os.listdir(folder)) <= {".DS_Store"}:
        (folder / ".DS_Store").unlink(missing_ok=True)
        folder.rmdir()
        folder = folder.parent


def _above(root: Path) -> Path:
    """The nearest folder that is there."""
    while not root.exists():
        root = root.parent
    return root


def _same_disk(source: Path, above: Path) -> bool:
    disk = source.stat().st_dev
    return disk == above.stat().st_dev and disk == source.parent.stat().st_dev


def _rename(source: Path, root: Path) -> None:
    if root.exists():  # (it has nothing in it)
        (root / ".DS_Store").unlink(missing_ok=True)
        root.rmdir()
    root.parent.mkdir(parents=True, exist_ok=True)
    os.rename(source, root)


def _lock(source: Path) -> Lock | None:
    try:
        return Lock(source / FOLDER / "lock")
    except OSError:  # on a disk that can only be read, where no one can be changing it
        return None


def _release(lock: Lock | None) -> None:
    if lock is not None:
        lock.release()
