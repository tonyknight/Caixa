"""What one does in the served page, kept in the vault: plays, stars, places in episodes, playlists.

The page sends all of it that the vault does not have yet, and sends it again until it is told that it has. So everything here can
be done twice without harm. Recordings are named by their marks, the first 16 characters of their fingerprints: the numbers of the
database change when it is made again.
"""

from __future__ import annotations

import json
import re
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, TypeVar

from qaudio import index, listening, playlists
from qaudio.errors import Busy, QaudioError
from qaudio.vault import PLAYLISTS, Vault

T = TypeVar("T")
A = TypeVar("A")
B = TypeVar("B")
Seen = tuple[tuple[str, int, int], ...]
MARK = re.compile(r"[0-9a-f]{16,64}")
TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", re.ASCII)
LONGEST = 1000  # characters of a title
NOTE = 100_000  # and of a note
WRONG = "The page asked for something this qaudio does not know."


class Keeper:
    """Keeps what the page of a vault asks for. The vault is open only while something is written, so that an import can run."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.lock = threading.Lock()
        self.seen: Seen | None = None  # the files in Playlists/, when they were looked at

    def look(self) -> None:
        """Before a page is given: playlists that somebody put there, or changed."""
        try:
            with self.lock:
                if self._behind():
                    with Vault.open(self.root) as vault:
                        self._look(vault)
        except (QaudioError, OSError, sqlite3.Error):
            pass  # (an import finds them too; and the page is as it was)

    def _behind(self) -> bool:
        """Whether the page may lack something: playlists that are new, or a change that was cut off."""
        return self.seen != _files(self.root) or index.is_unfinished(self.root)

    def _look(self, vault: Vault) -> None:
        with index.touching(vault) as touched:
            touched.lists = bool(playlists.keep(vault))
        self.seen = _files(self.root)

    def do(self, body: bytes) -> tuple[int, dict[str, Any]]:
        """Do what the page asks. The answer: what was refused, and the playlists, when they are not those the page has."""
        try:
            asked = Asked(json.loads(body))
        except (ValueError, RecursionError):
            return 400, {"wrong": WRONG}
        try:
            with self.lock:
                refused = self._do(asked)
                mark, lists = index.lists(self.root)
        except Busy:
            return 503, {"wrong": "qaudio is working on this vault."}
        except QaudioError as error:
            return 409, {"wrong": str(error)}
        except (OSError, sqlite3.Error) as error:
            return 500, {"wrong": f"The vault could not be written: {error}"}
        return 200, {"refused": refused, "mark": mark, **({"lists": lists} if mark != asked.mark else {})}  # fmt: skip

    def _do(self, asked: Asked) -> list[dict[str, str]]:
        """What could not be done, and why."""
        if not asked and not self._behind():
            return []
        refused = []
        with Vault.open(self.root) as vault:
            if self._behind():
                self._look(vault)
            with index.touching(vault) as touched:
                touched.recordings |= listening.played(vault, asked.plays)
                touched.recordings |= listening.give(vault, asked.stars)
                touched.recordings |= listening.left(vault, asked.places)
                for one in asked.lists:
                    touched.lists = True
                    try:
                        playlists.put(vault, one)
                    except QaudioError as error:
                        refused.append({"title": one.title, "why": str(error)})
                for file, mark in asked.gone:
                    touched.lists = True
                    try:
                        playlists.remove(vault, file, mark)
                    except QaudioError as error:
                        refused.append({"title": file, "why": str(error)})
            self.seen = _files(self.root)
        return refused


def _files(root: Path) -> Seen:
    """The files of the playlists, and when they were written."""
    seen = []
    for path in playlists.files_in(root / PLAYLISTS):
        about = path.stat()
        seen.append((str(path), about.st_mtime_ns, about.st_size))
    return tuple(seen)


class Asked:
    """What the page asks for, each part of it as it should be: a ValueError when it is not."""

    def __init__(self, said: object) -> None:
        said = _dict(said)
        self.mark = _text(said.get("mark", ""))  # of the playlists it has
        self.plays = _several(said.get("plays", []), lambda one: _pair(one, _mark, _time))
        self.stars = _by_mark(said.get("stars", {}), lambda one: _pair(one, _time, _stars))
        self.places = _by_mark(said.get("places", {}), _place)
        self.lists = _several(said.get("lists", []), _list)
        self.gone = _several(said.get("gone", []), lambda one: _pair(one, _file, _mark))

    def __bool__(self) -> bool:
        return bool(self.plays or self.stars or self.places or self.lists or self.gone)


def _dict(said: object) -> dict[str, Any]:
    if not isinstance(said, dict):
        raise ValueError
    return said


def _several(said: object, each: Callable[[object], T]) -> list[T]:
    if not isinstance(said, list):
        raise ValueError
    return [each(one) for one in said]


def _by_mark(said: object, each: Callable[[object], T]) -> dict[str, T]:
    return {_mark(name): each(one) for name, one in _dict(said).items()}


def _pair(said: object, first: Callable[[object], A], second: Callable[[object], B]) -> tuple[A, B]:
    if not isinstance(said, list) or len(said) != 2:
        raise ValueError
    return first(said[0]), second(said[1])


def _text(said: object, most: int = LONGEST) -> str:
    if not isinstance(said, str) or len(said) > most or "\0" in said:
        raise ValueError
    said.encode()  # (half a sign is none: a ValueError too)
    return said


def _mark(said: object) -> str:
    if not isinstance(said, str) or not MARK.fullmatch(said):
        raise ValueError
    return said


def _file(said: object) -> str:
    """Which one it is, the database knows: no other file is ever touched."""
    return _text(said)


def _time(said: object) -> str:
    """A moment as the database writes it, of this century and not of the days to come."""
    if not isinstance(said, str) or not TIME.fullmatch(said):
        raise ValueError
    when = datetime.fromisoformat(said.replace("Z", "+00:00"))
    if not 2000 <= when.year or when > datetime.now(timezone.utc) + timedelta(days=2):
        raise ValueError
    return said


def _number(said: object, most: float) -> float:
    if type(said) not in (int, float) or not 0 <= said <= most:  # type: ignore[operator]
        raise ValueError
    return said  # type: ignore[return-value]


def _stars(said: object) -> float:
    many = _number(said, 5)
    if many * 2 != int(many * 2):
        raise ValueError
    return many


def _place(said: object) -> tuple[str, float, str | None]:
    if not isinstance(said, list) or len(said) != 3:
        raise ValueError
    return _time(said[0]), _number(said[1], 1e7), said[2] and _time(said[2])


def _list(said: object) -> playlists.Asked:
    """One playlist. It is of songs, or of a query."""
    it = _dict(said)
    title = " ".join(_text(it.get("title")).split())
    if not title:
        raise ValueError
    file = None if it.get("file") is None else _file(it["file"])
    items = _several(it.get("items", []), _item)
    query = _text(it.get("query", ""), NOTE)
    return playlists.Asked(
        title, " ".join(_text(it.get("note", ""), NOTE).split()), query, _text(it.get("sort", "")), [] if query else items,
        file, _mark(it.get("mark")) if file is not None else "",
    )  # fmt: skip


def _item(said: object) -> str | dict[str, str]:
    if isinstance(said, str):
        return _mark(said)
    it = _dict(said)
    if set(it) - {"title", "creator", "album"}:
        raise ValueError
    return {name: _text(one) for name, one in it.items()}
