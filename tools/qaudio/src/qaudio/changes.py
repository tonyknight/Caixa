"""What one does in the served page, kept in the vault: plays, stars, places in episodes, playlists; notes and photos; and who is
meant, where the sources know several with one name.

The page sends all of it that the vault does not have yet, and sends it again until it is told that it has. So everything here can
be done twice without harm. Recordings are named by their marks, the first 16 characters of their fingerprints: the numbers of the
database change when it is made again.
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

from qaudio import answers, bring, describe, index, listening, lookup, playlists, scan, telling
from qaudio.errors import Busy, QaudioError
from qaudio.lookup import found
from qaudio.vault import PLAYLISTS, Vault

T = TypeVar("T")
A = TypeVar("A")
B = TypeVar("B")
Seen = tuple[tuple[str, int, int], ...]
MARK = re.compile(r"[0-9a-f]{16,64}")
TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", re.ASCII)
LONGEST = 1000  # characters of a title
NOTE = 100_000  # and of a note
PARTS = {"names": ("name", "cx_name WHERE name_id = ?"), "albums": ("cx_album", "cx_release WHERE release_id = ?")}  # fmt: skip
WRONG = "The page asked for something this qaudio does not know."


class Sources:
    """Those that are asked about artists and shows, for all vaults that are served: one after the other, as they want it."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.ask: lookup.asking.Asker | None = None

    def finish(self, looking: lookup.LookingUp) -> None:
        with self.lock:
            if self.ask is None or self.ask.gone():
                self.ask = lookup.asking.Asker()  # (one that did not answer is asked again)
            looking.ask = self.ask
            looking.finish()


class Keeper:
    """Keeps what the page of a vault asks for. The vault is open only while something is written, so that an import can run."""

    def __init__(self, root: Path, sources: Sources | None = None) -> None:
        self.root, self.sources = root, sources or Sources()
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
        """Do what the page asks, and answer it."""
        try:
            work = self._asked(json.loads(body))
        except (ValueError, RecursionError):
            return 400, {"wrong": WRONG}
        try:
            return 200, work()
        except Busy:
            return 503, {"wrong": "qaudio is working on this vault. Try it again in a moment."}
        except QaudioError as error:
            return 409, {"wrong": str(error)}
        except (OSError, sqlite3.Error) as error:
            return 500, {"wrong": f"The vault could not be written: {error}"}
        except Exception as error:  # (without an answer the browser would ask a second time)
            traceback.print_exc()
            return 500, {"wrong": f"qaudio stumbled over this. {type(error).__name__}: {error}"}

    def _asked(self, said: object) -> Callable[[], dict[str, Any]]:
        """What is to be done; a ValueError when it makes no sense."""
        it = _dict(said)
        if "note" in it:
            of, text, before = _exactly(it["note"], "of", "text", "before")
            if (
                not isinstance(of, list)
                or len(of) != 3
                or of[0] not in PARTS
                or type(of[1]) is not int
            ):
                raise ValueError
            return partial(self._note, of[0], of[1], _text(of[2]), _text(text, NOTE), _text(before, NOTE))  # fmt: skip
        if "photo" in it:
            number, name, image, instead = _exactly(it["photo"], "of", "name", "image", "instead")
            if type(number) is not int or not isinstance(image, str):
                raise ValueError
            content = base64.b64decode(image, validate=True)  # (its error is a ValueError)
            return partial(self._photo, number, _text(name), content, None if instead is None else _mark(instead))  # fmt: skip
        if "who" in it:
            kind, name, chosen = _exactly(it["who"], "kind", "name", "is")
            return partial(self._choose, _text(kind), _text(name), None if chosen is None else _text(chosen))  # fmt: skip
        if "missing" in it:
            return self._missing
        return self._check if "check" in it else partial(self._keep, Asked(it))

    def _keep(self, asked: Asked) -> dict[str, Any]:
        """The answer: what was refused, and the playlists, when they are not those the page has."""
        with self.lock:
            refused = self._do(asked)
            mark, lists = index.lists(self.root)
        return {"refused": refused, "mark": mark, **({"lists": lists} if mark != asked.mark else {})}  # fmt: skip

    # --- notes ---

    def _note(self, part: str, number: int, name: str, text: str, before: str) -> dict[str, Any]:
        """Write the notes on someone, or on an album. Whom the page means by a number is only sure with the name."""
        with self.lock, Vault.open(self.root) as vault:
            whom = _whom(vault, part, number, name)
            with index.touching(vault) as touched:
                touched.texts = True
                describe.note(vault, whom, text, before)
        return {"about": index.texts(self.root)}

    # --- photos ---

    def _photo(self, number: int, name: str, content: bytes, instead: str | None) -> dict[str, Any]:
        """Give an artist or a show a photo, in place of the one that the page showed."""
        with self.lock, Vault.open(self.root) as vault:
            mark = describe.photo(vault, _whom(vault, "names", number, name), content, instead)
        return {"picture": mark, "about": index.texts(self.root)}

    # --- who is meant ---

    def _check(self) -> dict[str, Any]:
        """Those of whom the sources know several."""
        with Vault.open(self.root, read_only=True) as vault:
            return {"waiting": [_waiting(one, said) for one, said in lookup.to_check(vault)]}

    def _missing(self) -> dict[str, Any]:
        """Those without a photo, and those without a text, by the reason."""
        with Vault.open(self.root, read_only=True) as vault:
            all, purpose = lookup.missing(vault), vault.purpose
        return {"missing": {what: telling.missing_by_reason(all, what, purpose) for what in ("photo", "text")}}  # fmt: skip

    def _choose(self, kind: str, name: str, chosen: str | None) -> dict[str, Any]:
        """That one is meant, or none of them. The one who is meant is looked up at once; the vault can be used meanwhile."""
        with self.lock, Vault.open(self.root) as vault:
            some = {(one.kind, one.name): (one, said) for one, said in lookup.to_check(vault)}
            if (kind, name) not in some:
                raise QaudioError(f"“{name}” does not wait for an answer any more.")
            one, said = some[kind, name]
            if chosen not in (None, *(it["id"] for it in said["candidates"])):
                raise QaudioError("The sources did not name that one.")
            path = vault.folder / answers.FILE
            said_so = answers.read(path)
            if chosen is None:
                said_so.say_leave(name)
            else:
                said_so.say_link(name, lookup.page_of(chosen))
            answers.write(path, said_so)
            if bring.follow(vault):
                scan.again(vault)
            if chosen is None:
                return {"state": "left"}
            looking = lookup.LookingUp(vault, only=(one.kind, one.key))
        self.sources.finish(looking)
        try:
            with self.lock, Vault.open(self.root) as vault:
                describe.written(vault)
                return {**_found(vault, one), "about": index.texts(self.root)}
        except Busy:
            return {"state": "later"}  # an import runs, and brings it to the page

    # --- plays, stars, places, playlists ---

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


def _whom(vault: Vault, part: str, number: int, name: str) -> describe.Subject:
    """Whom, or which album, the page means by a number. That is only sure with the name."""
    column, table = PARTS[part]
    ask = vault.database.execute
    if ask(f"SELECT {column} FROM {table}", (number,)).fetchone() != (name,):
        raise QaudioError("The vault is another than this page shows. Load it again.")
    is_show = ask("SELECT 1 FROM cx_recording WHERE show_id = ? LIMIT 1", (number,)).fetchone()
    return ("album" if part == "albums" else "show" if is_show else "artist"), number


def _waiting(one: lookup.Wanted, said: dict[str, Any]) -> dict[str, Any]:
    """Someone here, and who it could be."""
    some = [
        {"id": it["id"], "name": it["name"], "said": telling.candidate(it), "page": lookup.page_of(it["id"])}
        for it in said["candidates"]
    ]  # fmt: skip
    return {"kind": one.kind, "name": one.name, "recordings": one.recordings, "albums": [album.title for album in one.albums], "candidates": some}  # fmt: skip


def _found(vault: Vault, one: lookup.Wanted) -> dict[str, Any]:
    """What became of it, and the pictures that are here now."""
    said, ask = found.read(found.path(vault, one.kind, one.key)) or {}, vault.database.execute
    done = said.get("state") in ("found", "nobody", "together") and "left" not in said
    whose = ask("SELECT name_id, cover FROM cx_name WHERE name = ?", (one.name,)).fetchone()
    number, stands = whose or (None, None)  # (now another name, perhaps)
    picture = ask("SELECT picture FROM cx_portrait WHERE name_id = ?", (number,)).fetchone()
    covers = ask("SELECT release_id, cover FROM cx_release WHERE name_id = ? AND cover IS NOT NULL", (number,)).fetchall()  # fmt: skip
    return {"state": said["state"] if done else "waiting", "picture": picture and picture[0], "stands": stands, "covers": covers}  # fmt: skip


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
