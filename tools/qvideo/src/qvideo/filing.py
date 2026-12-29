"""Where a video goes in a vault: the first place in the purpose's `filing` whose values are all known (Rules, section 2)."""

from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from qvideo import names, naming
from qvideo.everyone import Everyone
from qvideo.film import Film
from qvideo.known import Known
from qvideo.metadata import Written
from qvideo.purposes import FIELD, Purpose


@dataclass
class Item:
    """A file on its way in, or one that is read again."""

    path: Path
    size: int
    modified: int  # nanoseconds
    film: Film
    known: Known
    came_as: str  # where it was in the folder it came from, with that folder's name in front
    beside: list[Path] = field(default_factory=list)  # what lies beside it and belongs to it
    place: str = ""  # in the vault
    prints: tuple[str, str] | None = None  # of the file, and of its film
    written: Written | None = None  # in a scan: what is written in it
    here: Known | None = (
        None  # in a scan: what is known when the folder it lies in counts too, if that is another
    )

    @property
    def film_bytes(self) -> int:
        return film_bytes(self.film, self.size)


def film_bytes(film: Film, size: int) -> int:
    """How long its film is: only what is as long can be the same."""
    return sum(size for _start, size in film.parts) if film.parts else size


class Filing:
    """The places in a vault, by its purpose."""

    def __init__(self, purpose: Purpose, everyone: Everyone, root: Path) -> None:
        self.purpose, self.everyone, self.root = purpose, everyone, root
        self.there: dict[str, dict[str, str]] = (
            {}
        )  # by a folder: those in it, by their names as compared
        self.waiting = {
            part.casefold() for one in purpose.filing for part in one.split("/")[:-1] if "{" not in part
        }  # fmt: skip

    def waits(self, path: str) -> bool:
        """Whether a file lies where those go of which too little is known: `Unsorted`, `Undated`."""
        return bool(self.waiting & {part.casefold() for part in path.split("/")[:-1]})

    def place(self, item: Item) -> str:
        """Where a file goes, from the vault. Every file has a place, and keeps its name."""
        return self.choose(item)[1]

    def choose(self, item: Item) -> tuple[bool, str]:
        """Its place, and whether anything was known of it."""
        name = unicodedata.normalize("NFC", item.path.name)
        values = self.values(item.known)
        for number, pattern in enumerate(self.purpose.filing, start=1):
            folder: str | None = ""
            for part in pattern.split("/")[:-1]:
                made = _filled(part, values)
                if not made:
                    break
                others = self._written(item.known) if "{artist}" in part else ()
                folder = self.known(folder or "", naming.folder(naming.inside(made)), others)
            else:
                return number < len(self.purpose.filing), f"{folder}/{name}" if folder else name
        raise AssertionError("the last place in `filing` takes every file")

    def known(self, parent: str, name: str, others: tuple[str, ...] = ()) -> str:
        """A folder as it is there already, however its name is written; else as it is to be made."""
        here = self.there.get(parent)
        if here is None:
            here = self.there[parent] = {}
            at = self.root / parent
            for one in sorted(os.listdir(at)) if at.is_dir() else []:
                if not one.startswith(".") and (at / one).is_dir():
                    here.setdefault(names.key(one), unicodedata.normalize("NFC", one))
        found = next(
            (here[key] for one in (name, *others) if (key := names.key(one)) in here), None
        )
        found = found or here.setdefault(names.key(name), name)
        return f"{parent}/{found}" if parent else found

    def values(self, known: Known) -> dict[str, str]:
        """What is known of a file, by the names that `filing` has for it."""
        found = {}
        if artists := known.of("artist"):
            found["artist"] = self.everyone.of(artists[0]).shown
        if date := known.values.get("cx_date"):
            found["year"] = str(date)[:4]
        return found

    def _written(self, known: Known) -> tuple[str, ...]:
        """The other ways in which the artist is written: their folder may be called so."""
        one = self.everyone.of(known.of("artist")[0])
        return tuple(naming.folder(naming.inside(spelling)) for spelling, _uses in one.spellings.most_common())  # fmt: skip


def _filled(pattern: str, values: Mapping[str, str]) -> str | None:
    """A folder of `filing` with its values; None when one is not known that must be. What stands in `[` and `]` may be left out."""

    def leave(mark: re.Match[str]) -> str:
        return _filled(mark[1], values) or ""

    pattern = re.sub(r"\[([^\[\]]*)\]", leave, pattern)
    if any(name not in values for name in FIELD.findall(pattern)):
        return None
    return FIELD.sub(lambda mark: values[mark[1]], pattern)
