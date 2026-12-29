"""A whole vault into another folder, as it is: videos, playlists, stars, plays, texts, pictures, answers and settings.

Every file is copied, checked against its original and given its times, by which qvideo knows that a video is as it was: nothing
is read, heard or looked up again. The settings go last, and with them the copy is a vault, so one that was stopped is not taken for
one, and the same call goes on from there. A move on the same disk renames the folder; to another, each original is deleted at the
end, once its copy has been checked.

Hidden files outside `.qvideo` stay where they are: qvideo looks at none. Of a folder that another program keeps, only what the vault
is made of comes, and nothing is ever moved.
"""

from __future__ import annotations

import errno
import hashlib
import json
import os
import shutil
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path, PurePosixPath
from typing import Any

from qvideo import config, database, library, naming, pages, scan
from qvideo.errors import QvideoError
from qvideo.files import write_text
from qvideo.lock import Lock
from qvideo.parallel import Workers
from qvideo.reading import Cancelled, Progress, never
from qvideo.vault import FOLDER, KEPT_BY, PLAYLISTS, Vault, vault_around

SETTINGS = f"{FOLDER}/{config.FILE}"
DATABASE = f"{FOLDER}/data/qvideo.db"
COPIED = "copied.json"  # what came, and whether all of it has
INCOMING = "incoming"  # where a file waits until it is checked
MOMENTARY = {"lock", COPIED}  # of .qvideo
FULL = {errno.ENOSPC, errno.EDQUOT, errno.EROFS}


@dataclass
class Copied:
    """What came, or would. Paths are from the vault's folder."""

    files: int = 0  # all of them, pictures and texts too
    bytes: int = 0
    needed: int = 0  # bytes of room it still takes; none when the folder is renamed
    free: int = 0
    renamed: bool = False  # the folder was moved as one
    failed: list[tuple[str, str]] = field(default_factory=list)  # which, and why
    originals_removed: int = 0
    stopped: bool = False


def copy_vault(
    source: Path,
    root: Path,
    *,
    move: bool = False,
    dry_run: bool = False,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Copied:
    """Bring the vault in `source` to `root`, which has nothing in it but an earlier try."""
    source, root = source.expanduser().resolve(), root.expanduser().resolve()
    with Vault.open(source, read_only=True) as vault:  # it is one, that can be read
        keeper, number = vault.config.in_place, vault.config.vault_id
        names = _names(vault)
    if move and keeper:
        raise QvideoError(f"{source} is used where it lies, by another program too. It can be copied, not moved.")  # fmt: skip
    if source == root or source in root.parents or root in source.parents:
        raise QvideoError(f"{root} and {source} are one inside the other.")
    earlier = _earlier(root, number)
    lock = _lock(source)
    try:
        sizes = {name: (source / name).stat().st_size for name in names}
        done, above = Copied(len(names), sum(sizes.values())), _above(root)
        done.free = shutil.disk_usage(above).free
        done.renamed = move and earlier is None and _same_disk(source, above)
        if not done.renamed:
            there = {name for name in names if _is_there(source / name, root / name)}
            done.needed = sum(size for name, size in sizes.items() if name not in there)
        if dry_run:
            return done
        if done.needed > done.free:
            raise QvideoError(
                f"There is not enough room for this: it needs {done.needed / 1e9:,.1f} GB, and {above} has"
                f" {done.free / 1e9:,.1f} GB free."
            )
        if done.renamed:
            _release(lock)
            lock = None
            try:
                _rename(source, root)
            except OSError:  # they looked like one disk and are not
                done.renamed = False
                lock = _lock(source)
        if not done.renamed and not Vault.exists(root):
            _Copying(source, root, names, done).run(earlier or [], workers, progress, cancelled)
        if done.stopped:
            return done
        checked = {} if done.renamed else _checked(source, root, names)
        with Vault.open(root) as vault:  # (nothing to read, but what the vault did not know yet)
            report = scan.scan(vault, workers=workers, progress=progress, cancelled=cancelled)
        done.stopped = report.stopped
        if move and not done.renamed and not report.stopped:
            _remove(source, names, checked, done)
        if not done.renamed and not report.stopped:
            _tell(root, names, finished=True)
    finally:
        _release(lock)
    if move and not done.stopped and library.has_page(source.parent):
        library.write_page(source.parent)
    return done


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
        cancelled: Cancelled,
    ) -> None:
        shutil.rmtree(self.incoming, ignore_errors=True)
        self.incoming.mkdir(parents=True)
        for name in set(earlier) - set(self.names):  # gone from the vault since the earlier try
            (self.root / name).unlink(missing_ok=True)
        _tell(self.root, self.names, finished=False)
        last = {SETTINGS, DATABASE}
        sizes = {name: (self.source / name).stat().st_size for name in self.names}
        many = [name for name in self.names if name not in last]
        came, far = 0, 0
        try:
            with Workers(workers) as pool:
                for name, why in pool.in_order(self._copy, many, cancelled):
                    came += 1
                    far += sizes[name]
                    if why:
                        self.done.failed.append((name, why))
                    if progress is not None:
                        progress("copying", self.done.bytes, far, name)
            self.done.stopped = came < len(many)
            if self.done.stopped:
                return
            self._copy_database()
            _, why = self._copy(SETTINGS)
            if why:
                raise QvideoError(f"The vault's settings could not be copied: {why}")
            if progress is not None:
                progress("copying", self.done.bytes, self.done.bytes, SETTINGS)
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
            if _sha256(part) != digest.hexdigest():
                return name, "the copy was not the same as the original"
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                return name, "it changed while it was being copied"
            place.parent.mkdir(parents=True, exist_ok=True)
            os.replace(part, place)
        except OSError as error:
            if error.errno in FULL:
                raise QvideoError(
                    f"{self.root} cannot take any more: {error.strerror}. Make room, then do the same again: it goes on from here."
                ) from error
            return name, error.strerror or str(error)
        finally:
            part.unlink(missing_ok=True)
        return name, ""

    def _copy_database(self) -> None:
        """Whole, whatever SQLite still keeps beside it."""
        part, place = self.incoming / "qvideo.db", self.root / DATABASE
        with closing(database.open_to_look(self.source / DATABASE)) as old:
            with closing(sqlite3.connect(part)) as new:
                old.backup(new)
        place.parent.mkdir(parents=True, exist_ok=True)
        os.replace(part, place)


def _sha256(file: Path) -> str:
    digest = hashlib.sha256()
    with file.open("rb") as read:
        while piece := read.read(1 << 20):
            digest.update(piece)
    return digest.hexdigest()


# --- what there is of it already ---


def _earlier(root: Path, number: str) -> list[str] | None:
    """The files of an earlier try that was stopped; refuses a folder that has something else."""
    said = _said(root)
    if Vault.exists(root) and (
        not said
        or said.get("finished") is not False
        or config.read(root / SETTINGS).vault_id != number
    ):
        raise QvideoError(f"There is already a qvideo vault in {root}.")
    if vault_around(root):
        raise QvideoError(f"{root} is inside the vault {vault_around(root)}. A vault cannot have another in it.")  # fmt: skip
    if said is None and root.exists():
        if not root.is_dir() or set(os.listdir(root)) - {".DS_Store"}:
            raise QvideoError(f"{root} has something in it already.")
    return None if said is None else copied(root)


def copied(root: Path) -> list[str] | None:
    """The files that came with a vault that was copied whole; None when it was not."""
    said = _said(root)
    return None if said is None else [str(one) for one in said.get("files", [])]


def _said(root: Path) -> dict[str, Any] | None:
    try:
        said = json.loads((root / FOLDER / COPIED).read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return said if isinstance(said, dict) else None


def _tell(root: Path, names: list[str], finished: bool) -> None:
    said = {"finished": finished, "files": names}
    write_text(root / FOLDER / COPIED, json.dumps(said, ensure_ascii=False, separators=(",", ":")))


def _names(vault: Vault) -> list[str]:
    """Every file of a vault, the videos first and the settings last."""
    source, names = vault.root, []
    ours = _ours(vault) if vault.config.in_place else None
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
            if inside and at.name == "data" and name.startswith("qvideo.") and name != "qvideo.db":
                continue  # what SQLite keeps beside the database, or a rebuild that was stopped
            path = (at / name).relative_to(source).as_posix()
            if (at / name).is_file() and (ours is None or inside or ours.has(path)):
                names.append(path)
    return sorted(names, key=lambda one: (one == SETTINGS, one.startswith(f"{FOLDER}/"), one))


@dataclass
class _Ours:
    """What belongs to a vault of a folder that another program keeps: the videos and what lies beside them, the playlists
    and the page. Not the other program's own files, nor folders of which nothing was taken in."""

    videos: set[str]  # and what belongs to each
    beside: set[str]  # folders
    page: str | None

    def has(self, path: str) -> bool:
        at = PurePosixPath(path)
        if path in self.videos or path == self.page or at.parts[0] == PLAYLISTS:
            return True
        return str(at.parent) in self.beside and not any(at.match(sign) for sign in KEPT_BY)


def _ours(vault: Vault) -> _Ours:
    videos, belong = set(), set()
    for path, beside in vault.database.execute("SELECT file_path, beside FROM cx_video"):
        videos.add(path)
        belong.update(json.loads(beside))
    above = {str(one) for path in videos for one in PurePosixPath(path).parents} - {"."}
    page = pages.page(vault.root)
    return _Ours(videos | belong, above, page.name if page else None)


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


# --- moving ---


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
            continue  # what is left there is still a vault
        if ours or (name in checked and _what(source / name) == checked[name]):
            (source / name).unlink()
            done.originals_removed += not ours
            folders.add((source / name).parent)
    if not failed:
        shutil.rmtree(source / FOLDER, ignore_errors=True)
    for folder in sorted(folders, key=lambda one: len(one.parts), reverse=True):
        naming.tidy(folder, source.parent)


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
