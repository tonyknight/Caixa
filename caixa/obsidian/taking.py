"""Notes read from their files and drawn, by as many processes as there is work for (Istanbul/Obsidian, D30)."""

from __future__ import annotations

import hashlib
import os
from concurrent.futures import Future
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Optional, Sequence

from caixa.parallel import USUAL_WORKERS, in_parallel

if TYPE_CHECKING:
    from .reading import Note

#: Notes that one process takes at a time, and from how many on more than one is worth its start.
TOGETHER, MANY = 200, 1000


@dataclass
class Taken:
    """A note, drawn, and what its file is like."""

    note: "Note"
    html: str
    sha256: str
    modified: float


@dataclass
class Took:
    notes: list[Taken] = field(default_factory=list)
    unreadable: list[tuple[str, str]] = field(default_factory=list)  # path, and why


def take(folder: str, paths: Sequence[str], strict: bool) -> Took:
    from . import drawing, reading  # (here, so that all else works where the packages for reading notes are not installed)

    took = Took()
    for path in paths:
        file = os.path.join(folder, *path.split("/"))
        try:
            with open(file, "rb") as handle:
                data = handle.read()
                modified = os.fstat(handle.fileno()).st_mtime
        except OSError as error:
            took.unreadable.append((path, error.strerror or str(error)))
            continue
        note = reading.read(data, path, strict)
        html = drawing.draw(note)
        took.notes.append(Taken(replace(note, tokens=[]), html, hashlib.sha256(data).hexdigest(), modified))
    return took


def _take(work: tuple[str, Sequence[str], bool]) -> Took:
    return take(*work)


def take_all(
    folder: Path,
    paths: Sequence[str],
    strict: bool = False,
    workers: Optional[int] = None,
    progress: Callable[[int], None] = lambda _done: None,
    stop: Callable[[], bool] = lambda: False,
) -> Took:
    """Every note of these paths, in their order. `progress` hears how many are done."""
    if len(paths) < MANY:
        took = take(str(folder), paths, strict)
        progress(len(paths))
        return took
    whole = Took()
    parts = [(str(folder), paths[at : at + TOGETHER], strict) for at in range(0, len(paths), TOGETHER)]
    done = 0

    def save(work: tuple[str, Sequence[str], bool], future: "Future[Took]") -> None:
        nonlocal done
        took = future.result()
        whole.notes += took.notes
        whole.unreadable += took.unreadable
        done += len(work[1])
        progress(done)

    in_parallel(parts, _take, save, workers or USUAL_WORKERS, stop=stop, processes=True, ordered=True)
    return whole
