"""Reading many files at once, in the workers' processes."""

from __future__ import annotations

import atexit
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator, Sequence, TypeVar

from qvideo import ffmpeg, metadata
from qvideo import exiftool as tools
from qvideo import film as films
from qvideo.answers import Answers
from qvideo.errors import QvideoError
from qvideo.exiftool import Exiftool
from qvideo.film import Film
from qvideo.filing import Item
from qvideo.known import know
from qvideo.metadata import Written
from qvideo.parallel import Gone, Workers
from qvideo.source import Candidate

Piece = TypeVar("Piece")
Done = TypeVar("Done")

READ = 8  # files a worker looks into at a time
TOGETHER = 64_000_000  # bytes, of what is read whole: more than one file at a time only when they are small

Cancelled = Callable[[], bool]
# What is done, of how many, how far, and with which file. What reads files whole counts their bytes.
Progress = Callable[[str, int, int, str], None]

PROTECTED = "copy-protected"
CLIP = "part of the photo"
TOO_MUCH = "reading it ended the program that did"
MARK = "Apple:ContentIdentifier"  # what a phone writes into a photo that has a clip


def never() -> bool:
    return False


@dataclass(frozen=True)
class How:
    """What a worker is told of the vault."""

    centre: str
    zone: str
    above: Path  # the folder that holds the one that is read
    answers: Answers
    scan: bool = False  # what is written in each is asked for too


@dataclass
class Look:
    """What a look into a file found."""

    path: Path
    item: Item | None = None  # None: it is no video, or one of these says why it is not taken
    why: str = ""  # it could not be read
    left: str = ""  # it is not to be taken


# --- exiftool, one for each worker --------------------------------------------------------------------

_running: dict[int, Exiftool] = {}
_guard = threading.Lock()


def _exiftool() -> Exiftool:
    own = threading.get_ident()
    with _guard:
        if own not in _running:
            _running[own] = Exiftool()
        return _running[own]


def finish() -> None:
    """Close those of this process."""
    with _guard:
        ended = list(_running.values())
        _running.clear()
    for one in ended:
        one.close()


atexit.register(finish)


def check(centre: str) -> None:
    """Whether what is needed to read them is there. Music videos can do without exiftool."""
    ffmpeg.needed()
    if centre == "day":
        tools.find()


# --- on a worker ----------------------------------------------------------------------------------------


def look(candidates: Sequence[Candidate], how: How) -> list[Look]:
    """What is inside a few files, and what is known of them."""
    found: list[Look] = []
    those: list[tuple[Look, Candidate, Film, int, int]] = []
    for one in candidates:
        said = Look(one.path)
        found.append(said)
        try:
            stat = one.path.stat()
            film = films.look(one.path)
        except (OSError, QvideoError) as error:
            said.why = (error.strerror if isinstance(error, OSError) else None) or str(error)
            continue
        if film is None:
            continue
        if film.locked:
            said.left = PROTECTED
            continue
        those.append((said, one, film, stat.st_size, stat.st_mtime_ns))
    written = _written([one for _said, one, *_ in those], [film for _s, _o, film, *_ in those], how)
    for (said, one, film, size, modified), wrote in zip(those, written):
        if wrote.mark and (photo := _clip_of(wrote.mark, one.photos)):
            said.left = f"{CLIP} {photo.name}"
            continue
        parts = one.path.relative_to(how.above).parts
        known = know(how.centre, one.path.stem, wrote, parts[-2::-1], how.answers)
        film.tags = {}
        said.item = Item(one.path, size, modified, film, known, "/".join(parts), list(one.beside))
        said.item.written = wrote if how.scan else None
    return found


def _written(files: Sequence[Candidate], those: Sequence[Film], how: How) -> list[Written]:
    if how.centre == "artist" and not ffmpeg.tool("exiftool"):
        return [metadata.by_ffmpeg(film.tags, film.container) for film in those]
    beside = {
        one.path: xmp for one in files for xmp in reversed(one.beside) if xmp.suffix.lower() == ".xmp"
    }  # fmt: skip

    def ask(some: Sequence[Candidate]) -> list[Written]:
        return metadata.read(_exiftool(), [one.path for one in some], how.centre, how.zone, beside)

    try:
        return ask(files)
    except QvideoError:  # one of them ended it: the others are not to pay for that
        done = []
        for one in files:
            finish()
            try:
                done += ask([one])
            except QvideoError as error:
                done.append(Written(error=str(error)))
        return done


def _clip_of(mark: str, photos: Sequence[Path]) -> Path | None:
    """The photo that it was taken with."""
    said = _exiftool().read(photos, [MARK]) if photos else []
    return next((path for path, one in zip(photos, said) if str(one.get(MARK) or "") == mark), None)


def know_films(
    files: Sequence[tuple[Path, Sequence[tuple[int, int]]]],
) -> list[tuple[str, str] | str]:
    """The fingerprints of a few files, whole and of their film; or why there are none."""
    done: list[tuple[str, str] | str] = []
    for path, parts in files:
        try:
            done.append(films.prints(path, parts))
        except OSError as error:
            done.append(error.strerror or str(error))
    return done


# --- handing it out ---------------------------------------------------------------------------------------


def pieces(items: Sequence[Piece], size: int) -> Iterator[Sequence[Piece]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def by_size(items: Sequence[Piece], size: Callable[[Piece], int]) -> Iterator[Sequence[Piece]]:
    """A few small files together, and a large one alone."""
    piece: list[Piece] = []
    held = 0
    for one in items:
        if piece and (held + size(one) > TOGETHER or len(piece) == READ):
            yield piece
            piece, held = [], 0
        piece.append(one)
        held += size(one)
    if piece:
        yield piece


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


def read(
    workers: Workers,
    files: Sequence[Candidate],
    how: How,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Iterator[Look]:
    """Look into files, several at a time; given in their order."""
    done = 0
    try:
        for looked in workers.in_order(
            lambda piece: one_by_one(
                workers, look, piece, lambda one: Look(one.path, why=TOO_MUCH), how
            ),
            pieces(files, READ),
            cancelled,
        ):
            yield from looked
            done += len(looked)
            if progress is not None:
                progress("reading", len(files), done, str(looked[-1].path))
    finally:
        finish()


def fingerprints(
    workers: Workers,
    items: Sequence[Item],
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Iterator[tuple[Item, tuple[str, str] | str]]:
    """The fingerprints of files, whole and of the film; or why there are none."""
    done, total = 0, sum(item.size for item in items)
    for piece, said in workers.in_order(
        lambda piece: (piece, one_by_one(workers, know_films, [(one.path, one.film.parts) for one in piece], lambda one: TOO_MUCH)),
        by_size(items, lambda one: one.size), cancelled,
    ):  # fmt: skip
        yield from zip(piece, said)
        done += sum(item.size for item in piece)
        if progress is not None:
            progress("comparing", total, done, str(piece[-1].path))
