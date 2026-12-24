"""Which names in the photos are one person (D26).

Photos name people as someone once wrote them. `.qfoto/people.yaml`, which is optional, says which
names belong together, the one to show, and a page about the person; and where the gallery's way back
leads. Another program writes it, or a person by hand. qfoto's own commands only read it.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

from qfoto.errors import QfotoError
from qfoto.files import write_text
from qfoto.library import FOLDER
from qfoto.words import fold

FILE = "people.yaml"
VERSION = 1


@dataclass(frozen=True)
class Person:
    """One person: the name to show, the other names photos have for them, and their page."""

    name: str
    names: tuple[str, ...] = ()
    link: str | None = None

    @property
    def keys(self) -> list[str]:
        """Every name, as names are compared."""
        return [same(name) for name in (self.name, *self.names)]


@dataclass(frozen=True)
class Back:
    """Where the gallery's way back leads, and what it is called."""

    name: str
    link: str


@dataclass(frozen=True)
class People:
    """What the file says."""

    people: tuple[Person, ...] = ()
    back: Back | None = None

    def __post_init__(self) -> None:
        whose: dict[str, Person] = {}
        for one in self.people:
            for name in (one.name, *one.names):
                other = whose.setdefault(same(name), one)
                if other is not one:
                    raise QfotoError(
                        f"“{name}” is given to two people, {other.name} and {one.name}. A name in the"
                        " photos can be only one person's."
                    )


def same(name: str) -> str:
    """A name as names are compared: without capitals, accents or spaces too many."""
    return " ".join(fold(name).split())


def path(root: Path) -> Path:
    return root / FOLDER / FILE


def read(root: Path) -> People:
    """What the file says; nobody when there is none. One that is wrong is an error that says where."""
    file = path(root)
    try:
        said = yaml.safe_load(file.read_text("utf-8"))
        return _people(said)
    except FileNotFoundError:
        return People()
    except (yaml.YAMLError, UnicodeDecodeError) as error:
        raise QfotoError(f"{file} cannot be read: {error}") from error
    except QfotoError as error:
        raise QfotoError(f"{file}: {error}") from error


def _people(said: Any) -> People:
    if said is None:
        return People()
    if not isinstance(said, Mapping):
        raise QfotoError("it should begin with: people_version: 1")
    version = said.get("people_version")
    if version != VERSION:
        raise QfotoError(
            f"its people_version is {version}, and this qfoto reads {VERSION}."
            if version
            else f"it does not say its form. Add a line: people_version: {VERSION}"
        )
    _known(said, {"people_version", "back", "people"}, "the file")
    listed = said.get("people") or []
    if not isinstance(listed, list):
        raise QfotoError("people should be a list")
    back = said.get("back")
    if back is not None:
        _known(back, {"name", "link"}, "back")
        back = Back(_text(back, "name", "back"), checked(_text(back, "link", "back")))
    return People(tuple(_person(one, k + 1) for k, one in enumerate(listed)), back)


def _person(said: Any, number: int) -> Person:
    where = f"person {number}"
    if isinstance(said, Mapping) and said.get("name"):
        where += f", {said['name']}"
    _known(said, {"name", "names", "link"}, where)
    names = said.get("names") or []
    if not isinstance(names, list) or not all(isinstance(one, str) and same(one) for one in names):
        raise QfotoError(f"{where}: names should be a list of names. One in digits needs quotes.")
    link = said.get("link")
    name = _text(said, "name", where)
    return Person(
        name,
        tuple(_tidy(one) for one in names),
        None if link is None else checked(_text(said, "link", where), where),
    )


def _known(said: Any, keys: set[str], where: str) -> None:
    if not isinstance(said, Mapping):
        raise QfotoError(f"{where}: this should have {', '.join(sorted(keys))}, and is {said!r}")
    strange = sorted(str(key) for key in said if key not in keys)
    if strange:
        raise QfotoError(f"{where}: there is no such thing as {strange[0]!r}")


def _text(said: Mapping[str, Any], key: str, where: str) -> str:
    value = said.get(key)
    if not isinstance(value, str) or not value.strip():
        raise QfotoError(f"{where}: it needs a {key}, as text")
    return _tidy(value)


def _tidy(text: str) -> str:
    return " ".join(text.split())


def checked(link: str, where: str = "back") -> str:
    """A link the gallery may show: a web address, or one from the Master Folder. Never one that runs
    something, or that only holds on one computer."""
    wrong = QfotoError(
        f"{where}: the link {link!r} should be a web address, or start from the Master Folder, such as"
        " ../people/ana.html"
    )
    if re.search(r"[\x00-\x1f\\]", link):
        raise wrong
    try:
        parts = urlsplit(link)
    except ValueError:
        raise wrong from None
    if parts.scheme.lower() in ("http", "https"):
        if not parts.netloc:
            raise wrong
    elif parts.scheme or parts.netloc or link.startswith("/") or ":" in link.split("/")[0]:
        raise wrong
    return link


HEAD = """\
# Which names in the photos are one person: the name to show, the other names photos have for them,
# and a page about them. And where the gallery's way back leads. Links start from the Master Folder.
# qfoto reads this file at each import and scan, and never changes it.
"""


def write(root: Path, people: Sequence[Person], back: Back | None = None) -> bool:
    """Write the file for another program; False when it says so already."""
    said: dict[str, Any] = {"people_version": VERSION}
    if back:
        said["back"] = {"name": back.name, "link": back.link}
    said["people"] = [
        {
            key: value
            for key, value in (("name", one.name), ("names", list(one.names)), ("link", one.link))
            if value
        }
        for one in people
    ]
    _people(said)  # (so that nothing is written that could not be read)
    text = yaml.safe_dump(said, allow_unicode=True, sort_keys=False, width=100)
    return write_text(path(root), HEAD + text)
