"""Reading many files at once, in the workers' processes."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Iterator, Sequence, TypeVar

from qaudio import sound, tags
from qaudio.filing import Item
from qaudio.parallel import Gone, Workers
from qaudio.sound import Sound

Piece = TypeVar("Piece")
Done = TypeVar("Done")

READ = 16  # files a worker's process reads at a time
KNOW = 4  # and whose fingerprints it takes: this reads them whole

Cancelled = Callable[[], bool]
Progress = Callable[
    [str, int, int, str], None
]  # what is done, of how many, how far, and with which file


def never() -> bool:
    return False


@dataclass
class Look:
    """What a look into a file found."""

    path: Path
    item: Item | None = None  # None: it is no audio, or `why` it could not be read
    why: str = ""


def folders(path: Path, above: Path | None) -> Sequence[str]:
    """The folders beneath `above` in which a file lies, the one it is in last."""
    return path.parent.relative_to(above).parts if above and above in path.parents else ()


def look(paths: Sequence[Path], above: Path | None) -> list[Look]:
    """What is inside a few files, and what their tags say. `above`: for spoken word, the folder beneath which folders may
    be called after a show."""
    done = []
    for path in paths:
        try:
            stat = path.stat()
            said = sound.look(path)
            if said is None or said.kind == "film":
                named = said is None and path.suffix[1:].lower() in sound.AUDIO
                done.append(Look(path, why=NO_SOUND if named else ""))
                continue
            read = tags.read(path, said, above is not None, folders(path, above))
            said.tags, read.cover = [], None  # (large, and read again when they are needed)
            done.append(Look(path, Item(path, stat.st_size, stat.st_mtime_ns, said, read)))
        except OSError as error:
            done.append(Look(path, why=error.strerror or str(error)))
    return done


NO_SOUND = "there is no sound in it that can be read"


def know(files: Sequence[tuple[Path, Sound]]) -> list[tuple[str, str] | str]:
    """The fingerprints of a few files, whole and of their sound; or why there are none."""
    done: list[tuple[str, str] | str] = []
    for path, said in files:
        try:
            done.append(prints(path, said.parts))
        except OSError as error:
            done.append(error.strerror or str(error))
    return done


def prints(path: Path, parts: Sequence[tuple[int, int]]) -> tuple[str, str]:
    """The SHA-256 of a file, and that of its sound, read once."""
    if any(start < sum(before) for before, (start, _size) in zip(parts, parts[1:])):
        return of_file(path), sound.fingerprint(
            path, Sound("", "", list(parts))
        )  # not in the file's order
    whole, heard = hashlib.sha256(), hashlib.sha256()
    waiting = iter(parts)
    start, size = next(waiting, (0, 0))
    at = 0
    with open(path, "rb") as file:
        while data := file.read(sound.CHUNK):
            whole.update(data)
            view, end = memoryview(data), at + len(data)
            while size:
                first, last = max(start, at), min(start + size, end)
                if first < last:
                    heard.update(view[first - at : last - at])
                if start + size > end:
                    break
                start, size = next(waiting, (0, 0))
            at = end
    return whole.hexdigest(), heard.hexdigest()


def of_file(path: Path) -> str:
    return sound.fingerprint(path, Sound("", "", [(0, path.stat().st_size)]))


def pieces(items: Sequence[Piece], size: int) -> Iterator[Sequence[Piece]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def one_by_one(
    workers: Workers,
    work: Callable[..., list[Done]],
    piece: Sequence[Piece],
    failed: Callable[[Piece], Done],
    *more: object,
) -> list[Done]:
    """Do `work` on a few items. When one is too much for the worker's process, only that one fails."""
    try:
        return workers.do(work, piece, *more)
    except Gone:
        if len(piece) == 1:
            return [failed(piece[0])]
        return [done for one in piece for done in one_by_one(workers, work, [one], failed, *more)]


TOO_MUCH = "reading it ended the program that did"


def read(
    workers: Workers,
    paths: Sequence[Path],
    above: Path | None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Iterable[Look]:
    """Look into files, several at a time; given in their order."""
    done = 0
    for looked in workers.in_order(
        lambda piece: one_by_one(
            workers, look, piece, lambda path: Look(path, why=TOO_MUCH), above
        ),
        pieces(paths, READ),
        cancelled,
    ):
        yield from looked
        done += len(looked)
        if progress is not None:
            progress("reading", len(paths), done, str(looked[-1].path))


def fingerprints(
    workers: Workers,
    items: Sequence[Item],
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Iterator[tuple[Item, tuple[str, str] | str]]:
    """The fingerprints of files, whole and of the sound; or why there are none."""
    done = 0
    given = [(item, (item.path, item.sound)) for item in items]
    for piece, said in workers.in_order(
        lambda piece: (piece, one_by_one(workers, know, [one for _item, one in piece], lambda one: TOO_MUCH)),
        pieces(given, KNOW), cancelled,
    ):  # fmt: skip
        yield from zip([item for item, _one in piece], said)
        done += len(piece)
        if progress is not None:
            progress("comparing", len(items), done, str(piece[-1][0].path))
