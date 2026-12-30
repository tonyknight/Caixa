"""A note as it was (Istanbul/Obsidian, D38): from the history that the box keeps of a vault. Nothing is written.

A day on which a note changed several times has the last of its texts. The links in it lead where they lead now."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

from caixa.box import Box
from caixa.collectors.inputs import InputError

from . import git, store
from .links import Places, address

if TYPE_CHECKING:
    from .reading import Note
    from .store import VaultRow


@dataclass(frozen=True)
class Day:
    day: str  # `2020-08-22`, where its author was
    path: str  # what the note was called
    text: str  # what Git calls what it said


@dataclass(frozen=True)
class _Vault:
    row: VaultRow
    folder: Path
    paths: list[str]
    repository: git.Repository

    def path(self, note: str) -> str:
        """The path of a note, from its address."""
        for path in self.paths:
            if address(path) == note:
                return path
        raise InputError(f"{note} is not in {self.row.name}.")


def days(box: Box, vault: str, note: str) -> dict[str, Any]:
    """The days on which a note changed, the newest first. `now`: it is the text the note still has."""
    there = _vault(box, vault)
    path = there.path(note)
    found = _days(there, path)
    said = [{"day": one.day, "called": address(one.path)} for one in found]
    if found and there.repository.contents([found[0].text])[found[0].text] == _read(there.folder, path):
        said[0]["now"] = True  # type: ignore[assignment]
    return {"days": said}


def on(box: Box, vault: str, note: str, day: str) -> dict[str, Any]:
    """The note as it was at the end of that day, as the page shows notes; its links say the address of where they lead."""
    from . import drawing, reader, reading

    there = _vault(box, vault)
    path = there.path(note)
    one = next((one for one in _days(there, path) if one.day == day), None)
    if one is None:
        raise InputError(f"{note} did not change on {day}.")
    was = reading.read(there.repository.contents([one.text])[one.text], path, there.row.strict)
    number = {name: at for at, name in enumerate(there.paths)}
    places = Places(number)

    @lru_cache(maxsize=None)
    def now(at: int) -> Note:
        try:
            return reading.read(_read(there.folder, there.paths[at]), there.paths[at], there.row.strict)
        except OSError:
            return reading.read(b"", there.paths[at])  # (it is not in the box's folder: it has no places)

    leads = [reader.lead(link.target, link.place, was, places, now, number) for link in was.links]
    ways = [(to if to < 0 else address(there.paths[to]), place) for to, place in leads]
    return {**reader.note_said(reader.Shown(was, drawing.draw(was)), ways, []), "called": address(one.path)}


def _vault(box: Box, name: str) -> _Vault:
    row = store.vaults_of(box).get(name)
    if row is None:
        raise InputError(f"There is no vault called {name}.")
    folder = box.root / store.SERVICE / row.name
    repository = git.of(folder)
    if repository is None or not row.commit:
        raise InputError(f"The box has no history of {name}.")
    with box.master(read_only=True) as master:
        return _Vault(row, folder, sorted(store.known(master, row)), repository)


def _days(there: _Vault, path: str) -> list[Day]:
    past = _history(str(there.folder), there.row.commit or "").get(path)
    by_day: dict[str, Day] = {}
    for one in sorted(past.versions if past else [], key=lambda one: one.when):
        by_day[one.when.strftime("%Y-%m-%d")] = Day(one.when.strftime("%Y-%m-%d"), one.path, one.text)
    return [by_day[day] for day in sorted(by_day, reverse=True)]


@lru_cache(maxsize=4)
def _history(folder: str, commit: str) -> dict[str, git.Past]:
    """Every note's past, up to a commit: it does not change, so it is read once."""
    return git.history(git.Repository(Path(folder)), commit).notes


def _read(folder: Path, path: str) -> bytes:
    return folder.joinpath(*path.split("/")).read_bytes()


__all__ = ["Day", "days", "on"]
