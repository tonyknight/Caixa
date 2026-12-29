"""What one does in the served page, kept in the vault: plays, stars, places, playlists, who or what a tag is, and pictures of
artists; and a video opened in this computer's own player.

The page sends all of it that the vault does not have yet, and sends it again until it is told that it has. So everything that is
kept can be done twice without harm. Videos are named by their marks, the first 16 characters of their fingerprints: the numbers of
the database change when it is made again.
"""

from __future__ import annotations

import base64
import json
import re
import sqlite3
import threading
import traceback
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from typing import Any, Callable, TypeVar

from qvideo import describe, index, listening, opening, playlists, scan, tags
from qvideo.errors import Busy, QvideoError
from qvideo.vault import PLAYLISTS, Vault

T = TypeVar("T")
A = TypeVar("A")
B = TypeVar("B")
Seen = tuple[tuple[str, int, int], ...]
Tag = tuple[str, str, "str | None"]  # how it is written, what it is, and which other one it is
MARK = re.compile(r"[0-9a-f]{16,64}")
TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", re.ASCII)
LONGEST = 1000  # characters of a title
NOTE = 100_000  # and of a note
WRONG = "The page asked for something this qvideo does not know."


class Keeper:
    """Keeps what the page of a vault asks for. The vault is open only while something is written, so that an import can run.
    One that is read-only keeps nothing: it opens videos."""

    def __init__(self, root: Path, read_only: bool = False) -> None:
        self.root, self.read_only = root, read_only
        self.lock = threading.Lock()
        self.seen: Seen | None = None  # the files in Playlists/, when they were looked at

    def look(self) -> None:
        """Before a page is given: playlists that somebody put there, or changed."""
        if self.read_only:
            return
        try:
            with self.lock:
                if self._behind():
                    with Vault.open(self.root) as vault:
                        self._look(vault)
        except (QvideoError, OSError, sqlite3.Error):
            pass  # (an import finds them too; and the page is as it was)

    def _behind(self) -> bool:
        """Whether the page may lack something: playlists that are new, or a change that was cut off."""
        return self.seen != _files(self.root) or index.is_unfinished(self.root)

    def _look(self, vault: Vault) -> None:
        with index.touching(vault) as touched:
            touched.lists = bool(playlists.keep(vault))
        self.seen = _files(self.root)

    def do(self, body: bytes) -> tuple[int, dict[str, Any]]:
        """Do what the page asks, and answer it."""
        try:
            said = _dict(json.loads(body))
            work = self._asked(said)
        except (ValueError, RecursionError):
            return 400, {"wrong": WRONG}
        if self.read_only and "open" not in said:
            return 403, {"wrong": "This is shown read-only."}
        try:
            return 200, work()
        except Busy:
            return 503, {"wrong": "qvideo is working on this vault. Try it again in a moment."}
        except QvideoError as error:
            return 409, {"wrong": str(error)}
        except (OSError, sqlite3.Error) as error:
            return 500, {"wrong": f"The vault could not be written: {error}"}
        except Exception as error:  # (without an answer the browser would ask a second time)
            traceback.print_exc()
            return 500, {"wrong": f"qvideo stumbled over this. {type(error).__name__}: {error}"}

    def _asked(self, it: dict[str, Any]) -> Callable[[], dict[str, Any]]:
        """What is to be done; a ValueError when it makes no sense."""
        if "open" in it:
            [mark] = _exactly(it, "open")
            return partial(self._open, _mark(mark))
        if "picture" in it:
            number, name, image, instead = _exactly(it["picture"], "of", "name", "image", "instead")
            if type(number) is not int or not isinstance(image, str):
                raise ValueError
            content = base64.b64decode(image, validate=True)  # (its error is a ValueError)
            return partial(self._picture, number, _text(name), content, None if instead is None else _mark(instead))  # fmt: skip
        return partial(self._keep, Asked(it))

    def _open(self, mark: str) -> dict[str, Any]:
        """Open a video of this vault in the computer's own player. Nothing is written, so this can be done read-only too."""
        with Vault.open(self.root, read_only=True) as vault:
            opening.play(vault, mark)
        return {}

    def _keep(self, asked: Asked) -> dict[str, Any]:
        """The answer: what was refused, and the playlists, when they are not those the page has."""
        with self.lock:
            refused = self._do(asked)
            mark, lists = index.lists(self.root)
        return {"refused": refused, "mark": mark, **({"lists": lists} if mark != asked.mark else {})}  # fmt: skip

    def _picture(self, number: int, name: str, content: bytes, instead: str | None) -> dict[str, Any]:  # fmt: skip
        """Give an artist a picture, in place of the one that the page showed. Whom it means by a number is only sure with the name."""
        with self.lock, Vault.open(self.root) as vault:
            there = vault.database.execute("SELECT name FROM cx_name WHERE name_id = ?", (number,)).fetchone()  # fmt: skip
            if there != (name,):
                raise QvideoError("The vault is another than this page shows. Load it again.")
            mark = describe.picture(vault, number, content, instead)
        return {"picture": mark, "about": index.texts(self.root)}

    def _do(self, asked: Asked) -> list[dict[str, str]]:
        """What could not be done, and why."""
        if not asked and not self._behind():
            return []
        with Vault.open(self.root) as vault:
            if self._behind():
                self._look(vault)
            refused = _say(vault, asked.tags)
            with index.touching(vault) as touched:
                touched.videos |= listening.played(vault, asked.plays)
                touched.videos |= listening.give(vault, asked.stars)
                touched.videos |= listening.left(vault, asked.places)
                for one in asked.lists:
                    touched.lists = True
                    try:
                        playlists.put(vault, one)
                    except QvideoError as error:
                        refused.append({"title": one.title, "why": str(error)})
                for file, mark in asked.gone:
                    touched.lists = True
                    try:
                        playlists.remove(vault, file, mark)
                    except QvideoError as error:
                        refused.append({"title": file, "why": str(error)})
            self.seen = _files(self.root)
        return refused


def _say(vault: Vault, said: list[Tag]) -> list[dict[str, str]]:
    """Write down who or what some tags are, and follow it; what was refused."""
    if not said:
        return []
    path, refused = vault.folder / tags.FILE, []
    try:
        if vault.purpose.centre != "day":
            raise QvideoError("The videos of this vault have no tags.")
        answers = tags.read_answers(path)
        for name, part, same in said:
            if same is None:
                answers.say(name, part)
            elif there := tags.called(vault.database, same):
                answers.say_same(name, there[0], part)
            else:
                refused.append({"title": name, "why": f"Nobody and nothing here is called {same}."})
        tags.write(path, answers)
        scan.heed(vault)
    except QvideoError as error:
        refused.append({"title": "", "why": str(error)})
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
        self.places = _by_mark(
            said.get("places", {}), lambda one: _pair(one, _time, lambda it: _number(it, 1e7))
        )
        self.tags = _several(said.get("tags", []), _tag)
        self.lists = _several(said.get("lists", []), _list)
        self.gone = _several(said.get("gone", []), lambda one: _pair(one, _file, _mark))

    def __bool__(self) -> bool:
        return bool(self.plays or self.stars or self.places or self.tags or self.lists or self.gone)


def _dict(said: object) -> dict[str, Any]:
    if not isinstance(said, dict):
        raise ValueError
    return said


def _exactly(said: object, *names: str) -> list[Any]:
    """The values of these names, and no others."""
    it = _dict(said)
    if set(it) != set(names):
        raise ValueError
    return [it[name] for name in names]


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


def _tag(said: object) -> Tag:
    if not isinstance(said, list) or len(said) != 3 or said[1] not in tags.PARTS:
        raise ValueError
    name, part, same = said
    if not _text(name).strip() or (part == "none" and same is not None):
        raise ValueError
    return name, part, None if same is None else _text(same)


def _list(said: object) -> playlists.Asked:
    """One playlist. It is of videos, or of a query."""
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
    if set(it) - {"title", "creator"}:
        raise ValueError
    return {name: _text(one) for name, one in it.items()}
