"""Notes read from their files and drawn, by as many processes as there is work for (Istanbul/Obsidian, D30)."""

from __future__ import annotations

import hashlib
import os
from concurrent.futures import Future
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Mapping, Optional, Sequence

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
    size: int


@dataclass
class Took:
    notes: list[Taken] = field(default_factory=list)
    unreadable: list[tuple[str, str]] = field(default_factory=list)  # path, and why


Texts = Mapping[str, str]  # path → what Git calls the text of a note


def take(folder: str, paths: Sequence[str], strict: bool, texts: Optional[Texts] = None) -> Took:
    from . import drawing, reading  # (here, so that all else works where the packages for reading notes are not installed)

    took = Took()
    committed = _committed(folder, [texts[path] for path in paths]) if texts is not None else {}

    def take_in(path: str, data: bytes, modified: float) -> None:
        note = reading.read(data, path, strict)
        html = drawing.draw(note)
        took.notes.append(Taken(replace(note, tokens=[]), html, hashlib.sha256(data).hexdigest(), modified, len(data)))

    for path in paths:
        if texts is not None:
            take_in(path, committed[texts[path]], 0)
            continue
        file = os.path.join(folder, *path.split("/"))
        try:
            with open(file, "rb") as handle:
                data = handle.read()
                modified = os.fstat(handle.fileno()).st_mtime
        except OSError as error:
            took.unreadable.append((path, error.strerror or str(error)))
            continue
        take_in(path, data, modified)
    return took


def _committed(folder: str, texts: Sequence[str]) -> dict[str, bytes]:
    from .git import Repository

    return Repository(Path(folder)).contents(texts)


def _take(work: tuple[str, Sequence[str], bool, Optional[Texts]]) -> Took:
    return take(*work)


def take_all(
    folder: Path,
    paths: Sequence[str],
    strict: bool = False,
    workers: Optional[int] = None,
    progress: Callable[[int], None] = lambda _done: None,
    stop: Callable[[], bool] = lambda: False,
    texts: Optional[Texts] = None,
) -> Took:
    """Every note of these paths, in their order. `progress` hears how many are done. `texts`: read them out of the folder's
    repository, and not from its files; when they were changed is not known then."""
    if len(paths) < MANY:
        took = take(str(folder), paths, strict, texts)
        progress(len(paths))
        return took
    whole = Took()
    some = [paths[at : at + TOGETHER] for at in range(0, len(paths), TOGETHER)]
    parts = [(str(folder), part, strict, None if texts is None else {path: texts[path] for path in part}) for part in some]
    done = 0

    def save(work: tuple[str, Sequence[str], bool, Optional[Texts]], future: "Future[Took]") -> None:
        nonlocal done
        took = future.result()
        whole.notes += took.notes
        whole.unreadable += took.unreadable
        done += len(work[1])
        progress(done)

    in_parallel(parts, _take, save, workers or USUAL_WORKERS, stop=stop, processes=True, ordered=True)
    return whole
