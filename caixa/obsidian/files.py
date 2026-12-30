"""Writing files so that no reader ever sees half of one, and putting a vault's notes into the box (Istanbul/Obsidian, D6, D12)."""

from __future__ import annotations

import errno
import hashlib
import os
import tempfile
from concurrent.futures import Future
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

from caixa.parallel import in_parallel

from .links import folded

CHANGED = "changed in the box"
#: Files that one worker puts in place at a time.
TOGETHER = 100
#: What a computer puts into a folder by itself: with nothing else in it, the folder is empty.
_LITTER = {".DS_Store", "Thumbs.db", "desktop.ini"}
#: Errors that every other file would meet too.
_FOR_ALL = {errno.ENOSPC, errno.EDQUOT, errno.EROFS}


def write_bytes(path: Path, content: bytes, through: Optional[Path] = None, modified: Optional[float] = None) -> bool:
    """Put `content` at `path` in one step; False when it was there already and nothing was written. `through`: the folder on the
    same disk in which it is made ready, so that nothing is left beside it when this is killed."""
    try:
        if not path.is_symlink() and path.stat().st_size == len(content) and path.read_bytes() == content:
            return False
    except (FileNotFoundError, NotADirectoryError):
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    if through is not None:
        through.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(prefix=".caixa-", dir=through or path.parent)
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(content)
        os.chmod(name, 0o644)
        if modified is not None:
            os.utime(name, (modified, modified))
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise
    return True


def write_text(path: Path, text: str) -> bool:
    """The same for text, in UTF-8."""
    return write_bytes(path, text.encode("utf-8"))


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def free_name(folder: Path, path: str) -> str:
    """A name beside `path` for what somebody changed: `Boat (changed in the box).md`."""
    stem, ending = os.path.splitext(path)
    number = 1
    while True:
        other = f"{stem} ({CHANGED}{f' {number}' if number > 1 else ''}){ending}"
        if not os.path.lexists(folder.joinpath(*other.split("/"))):
            return other
        number += 1


@dataclass
class Outcome:
    written: list[str] = field(default_factory=list)
    kept: dict[str, str] = field(default_factory=dict)  # what somebody changed: its path, and where it is now
    failed: dict[str, str] = field(default_factory=dict)  # path, and why


@dataclass
class Mirror:
    """A vault's folder in the box, made to be what the vault is. `through`: a folder on the same disk, for files half-way."""

    folder: Path
    through: Path

    def at(self, path: str) -> Path:
        return self.folder.joinpath(*path.split("/"))

    def make(
        self,
        wanted: Mapping[str, str],
        content: Callable[[str], tuple[bytes, float]],
        ours: Mapping[str, set[str]],
        leaving: Mapping[str, set[str]],
        workers: int,
        progress: Callable[[int], None] = lambda _done: None,
        stop: Callable[[], bool] = lambda: False,
    ) -> Outcome:
        """Put each of `wanted` (path → SHA-256) in place, and take out each of `leaving`. `ours` and `leaving` say by path which
        files Caixa itself wrote there; any other is somebody's, and is kept beside. `content` gives a file and its date."""
        said = Outcome()
        self._capitals(wanted, leaving)
        for path, known in leaving.items():
            if path not in wanted:
                self._leave(path, known, said)
        paths, done = list(wanted), 0

        def put(some: Sequence[str]) -> Outcome:
            mine = Outcome()
            for path in some:
                try:
                    written, kept = self._put(path, wanted[path], content, ours.get(path, set()) | leaving.get(path, set()))
                except OSError as error:
                    if error.errno in _FOR_ALL:
                        raise
                    mine.failed[path] = error.strerror or str(error)
                    continue
                if written:
                    mine.written.append(path)
                if kept:
                    mine.kept[path] = kept
            return mine

        def save(some: Sequence[str], future: "Future[Outcome]") -> None:
            nonlocal done
            mine = future.result()
            said.written += mine.written
            said.kept |= mine.kept
            said.failed |= mine.failed
            done += len(some)
            progress(done)

        parts = [paths[at : at + TOGETHER] for at in range(0, len(paths), TOGETHER)]
        in_parallel(parts, put, save, workers, stop=stop, ordered=True)
        return said

    def _put(
        self, path: str, wanted: str, content: Callable[[str], tuple[bytes, float]], known: set[str]
    ) -> tuple[bool, Optional[str]]:
        here, kept = self.at(path), None
        self._own(here)
        if os.path.lexists(here):
            is_link = here.is_symlink()
            now = "" if is_link else sha256(here.read_bytes())
            if now == wanted:
                return False, None
            if is_link:
                here.unlink()  # (the file that it leads to is somewhere else, and stays)
            elif now not in known:
                kept = self._beside(path)
        data, modified = content(path)
        write_bytes(here, data, through=self.through, modified=modified)
        if sha256(here.read_bytes()) != wanted:
            raise OSError("The copy in the box is not the same as the note.")
        return True, kept

    def _leave(self, path: str, known: set[str], said: Outcome) -> None:
        here = self.at(path)
        try:
            self._own(here)
            if here.is_symlink() or sha256(here.read_bytes()) in known:
                here.unlink()
            else:
                said.kept[path] = self._beside(path)
        except (FileNotFoundError, NotADirectoryError):
            return
        except OSError as error:
            said.failed[path] = error.strerror or str(error)
            return
        self._tidy(here.parent)

    def _own(self, here: Path) -> None:
        """Nothing is written or taken out through a link that somebody made in place of a folder: it leads out of the box."""
        for folder in here.parents:
            if folder == self.folder:
                return
            if folder.is_symlink():
                raise OSError(f"{folder.name} is a link to another place.")

    def _beside(self, path: str) -> str:
        """Another name for the file at `path`, which somebody changed."""
        other = free_name(self.folder, path)
        os.rename(self.at(path), self.at(other))
        return other

    def _capitals(self, wanted: Mapping[str, str], leaving: Mapping[str, set[str]]) -> None:
        """On a disk that does not tell capitals apart, `boat.md` that is now `Boat.md` is one file, and so it is with folders:
        they get their new name first, so that taking out the old one does not take out the new one."""
        by = {folded(path): path for path in wanted}
        for path in leaving:
            new = by.get(folded(path))
            if new is None or path in wanted:
                continue
            old_parts, new_parts = path.split("/"), new.split("/")
            for depth in range(1, len(new_parts) + 1):
                old, other = self.at("/".join([*new_parts[: depth - 1], old_parts[depth - 1]])), self.at(
                    "/".join(new_parts[:depth])
                )
                if old != other and old.exists() and other.exists() and os.path.samefile(old, other):
                    os.rename(old, other)

    def _tidy(self, folder: Path) -> None:
        """Take out folders that are left with nothing in them."""
        while folder != self.folder and self.folder in folder.parents:
            try:
                names = set(os.listdir(folder))
                if names - _LITTER:
                    return
                for name in names:
                    (folder / name).unlink()
                folder.rmdir()
            except OSError:
                return
            folder = folder.parent
