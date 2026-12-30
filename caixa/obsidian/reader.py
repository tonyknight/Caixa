"""The page that shows the notes, and what it reads (Istanbul/Obsidian, D2, D30).

A page opened from a folder can load scripts and nothing else, so its data are scripts too, each of which hands one text of
JSON to the page:

    index.html              the page, for all vaults
    .reader/app/            its scripts and its look
    .reader/data/vaults.js  the vaults
    .reader/data/people.js  which names are those of somebody that the box has a page of (`caixa.obsidian.people`)
    .reader/data/v1/index.js     of one vault: what lists and links need of every note
    .reader/data/v1/0.js …       the notes themselves, in pieces of about half a megabyte, each with where its links lead and
                                 which notes link to it

A vault is written as a whole each time. Index and pieces have the same `mark`, by which a page that was open meanwhile sees
that it has to begin again.

A note has its number in the vault, in the order of the paths. A link leads to such a number, or to `UNWRITTEN` or `FILE`.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from importlib import resources
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterable, Iterator, Mapping, Optional, Sequence

from . import links
from .dates import USUAL, When, daily
from .files import write_bytes, write_text
from .links import Places, address, folded, is_file, last

if TYPE_CHECKING:
    from importlib.resources.abc import Traversable

    from .reading import Note

FOLDER = ".reader"
#: Says of a vault's data what drew it, and which files it has.
DRAWN = "drawn.txt"
UNWRITTEN, FILE = -1, -2
Way = tuple[Any, str]  # where a link leads: a note, by its number, or one of these two; and the place in it
PIECE = 500_000  # characters of the notes in one


@dataclass(frozen=True)
class Shown:
    """A note as the page has it."""

    note: Note
    html: str
    written: Optional[When] = None
    weak: bool = False  # the date is only that of the file
    changed: Optional[datetime] = None
    versions: int = 0  # how many there were, of a note in a repository
    gone: bool = False  # it is no longer in the vault


@dataclass(frozen=True)
class Vault:
    key: str  # its folder in the reader's data: `v1`
    name: str
    about: dict[str, Any]  # what else the page says of it
    daily: str = USUAL  # how it calls its daily notes


def order(path: str) -> list[tuple[Any, ...]]:
    """Paths in the order in which people read them: `Note 9` before `Note 10`, and a folder's notes together."""
    return [tuple(int(part) if part.isdecimal() else part for part in _parts(name)) for name in path.split("/")]


def _parts(name: str) -> list[str]:
    parts = re.split(r"(\d+)", folded(name))
    return [part if number % 2 == 0 else str(int(part)) for number, part in enumerate(parts)]


def write_vault(root: Path, vault: Vault, shown: Iterable[Shown]) -> int:
    """The data of a vault, under the folder `root` of all vaults. How many files were written."""
    notes = sorted(shown, key=lambda one: (order(one.note.path), one.note.path))
    number = {one.note.path: at for at, one in enumerate(notes)}
    places = Places(number)
    leads: list[list[Way]] = []

    def note_of(at: int) -> Note:
        return notes[at].note

    back: list[list[list[Any]]] = [[] for _ in notes]
    for at, one in enumerate(notes):
        mine = []
        for link in one.note.links:
            to, place = lead(link.target, link.place, one.note, places, note_of, number)
            mine.append((to, place))
            if to >= 0 and to != at:
                back[to].append([at, link.around, link.shown, *([1] if link.property is not None else [])])
        leads.append(mine)

    pieces, sizes = [0], 0
    for at, one in enumerate(notes):
        if sizes > PIECE:
            pieces.append(at)
            sizes = 0
        sizes += len(one.html)
    index = _index(vault, notes, pieces)
    index["mark"] = hashlib.sha256(
        "".join(f"{one.note.path}\0{hash_of(one.html)}\0" for one in notes).encode("utf-8", "surrogatepass")
        + _json(index).encode()
    ).hexdigest()[:16]
    data = root / FOLDER / "data" / vault.key
    out_of_date(root, vault.key)
    written = int(write_text(data / "index.js", call(f"{vault.key}/index", index)))
    for piece, first in enumerate(pieces):
        last = pieces[piece + 1] if piece + 1 < len(pieces) else len(notes)
        held = [note_said(notes[at], leads[at], back[at]) for at in range(first, last)]
        said = call(f"{vault.key}/{piece}", {"mark": index["mark"], "first": first, "notes": held})
        written += write_text(data / f"{piece}.js", said)
    for old in data.glob("*.js"):
        if old.stem.isdigit() and int(old.stem) >= len(pieces):
            old.unlink()
    write_text(data / DRAWN, "\n".join([made_by(), "index.js", *(f"{piece}.js" for piece in range(len(pieces)))]))
    return written


def hash_of(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def lead(
    target: str, place: str, source: Note, places: Places, note_of: Callable[[int], Note], number: dict[str, int]
) -> tuple[int, str]:
    """Where a link leads: a note's number, and the place in it that it is about, if it has it; or, of a note that was never written,
    its name. `note_of`: the note of a number."""
    path = places.find(target, source.path)
    if path is None:
        return (FILE, "") if is_file(target) else (UNWRITTEN, last(target))
    to = number[path]
    if not place:
        return to, ""
    note = note_of(to)
    if place.startswith("^"):
        return to, f"b-{place[1:]}" if place[1:] in note.marks else ""
    heading = links.heading(note.headings, place)
    return to, "" if heading is None else f"h{heading}"


def _index(vault: Vault, notes: Sequence[Shown], pieces: list[int]) -> dict[str, Any]:
    tags: dict[str, tuple[str, list[int]]] = {}
    day_of = daily(vault.daily)
    days = [day_of(address(one.note.path)) for one in notes]
    for at, one in enumerate(notes):
        for tag, _where in one.note.tags:
            tags.setdefault(folded(tag), (tag, []))[1].append(at)
    return {
        "name": vault.name,
        "notes": [address(one.note.path) for one in notes],
        "aliases": {at: one.note.aliases for at, one in enumerate(notes) if one.note.aliases},
        "written": [_day(one.written) for one in notes],
        "weak": [at for at, one in enumerate(notes) if one.weak],
        "changed": [one.changed.strftime("%Y-%m-%d") if one.changed else "" for one in notes],
        "gone": [at for at, one in enumerate(notes) if one.gone],
        "daily": [[at, day.isoformat()] for at, day in enumerate(days) if day is not None],
        "tags": [tags[key] for key in sorted(tags)],
        "pieces": pieces,
    }


def _day(when: Optional[When]) -> str:
    """As much of the date as is known."""
    if when is None:
        return ""
    return when.moment.strftime({"year": "%Y", "month": "%Y-%m"}.get(when.precision, "%Y-%m-%d"))


def note_said(one: Shown, leads: Sequence[Way], back: list[list[Any]]) -> dict[str, Any]:
    """A note as the page gets it."""
    note = one.note
    exact = one.written.moment.strftime("%H:%M") if one.written and one.written.precision in ("second", "minute") else ""
    return {
        "html": one.html,
        "properties": _properties(note, [lead for link, lead in zip(note.links, leads) if link.property is not None]),
        "tags": [tag for tag, _where in note.tags],
        "headings": note.headings,
        "links": [to for link, to in zip(note.links, leads) if link.property is None],  # (by the numbers in its text)
        "back": back,
        **({"time": exact} if exact else {}),
        **({"versions": one.versions} if one.versions else {}),
    }


def _properties(note: Note, leads: Sequence[Way]) -> list[list[Any]]:
    """The properties as they are to be read: each with its words, and in place of a link its words and where it leads. The tags
    are shown by themselves."""
    from .reading import items, property_link

    ways = iter(leads)
    shown: list[list[Any]] = []
    for name, value in note.properties.items():
        said: list[Any] = []
        for one in items(value):
            link = property_link(name, one)
            said.append(_words(one) if link is None else [link.shown, next(ways)])
        if folded(name) not in ("tags", "tag"):
            shown.append([name, said])
    return shown


def _words(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    return _json(value) if isinstance(value, (dict, list)) else str(value)


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def call(name: str, data: Any) -> str:
    """A script that hands something to the page: as a text, which a browser reads faster, and which cannot be code."""
    said = json.dumps(_json(data), ensure_ascii=False)
    said = said.encode("utf-8", "replace").decode("utf-8")  # (half a character, from a name that is no text)
    return f"take({json.dumps(name)},{said});\n"


def made_by() -> str:
    """What draws the notes: these files of Caixa, and the packages that they use. When one is another, all is drawn anew."""
    said = hashlib.sha256()
    for file in sorted(resources.files("caixa.obsidian").iterdir(), key=lambda one: one.name):
        if file.name.endswith(".py"):
            said.update(file.read_bytes())
    for package in ("markdown-it-py", "mdit-py-plugins", "nh3", "Pygments", "PyYAML"):
        try:
            said.update(f"{package} {version(package)}\n".encode())
        except PackageNotFoundError:
            continue
    return said.hexdigest()


def whole(root: Path, vault: str) -> bool:
    """Whether a vault's data is all there, as Caixa would draw it now."""
    data = root / FOLDER / "data" / vault
    try:
        by, names = (data / DRAWN).read_text("utf-8").split("\n", 1)
    except (OSError, ValueError):
        return False
    return by == made_by() and set(names.split()) == {one.name for one in data.glob("*.js")}


def app_whole(root: Path) -> bool:
    """Whether the page and its scripts are those of this Caixa."""
    for name, one in _files(resources.files("caixa.obsidian") / "page"):
        there = root / name if name == "index.html" else root / FOLDER / "app" / name
        if not there.is_file() or there.read_bytes() != one.read_bytes():
            return False
    return True


def out_of_date(root: Path, vault: str) -> None:
    """Something is about to change: until the vault is drawn again, what is there is not to be taken for whole."""
    (root / FOLDER / "data" / vault / DRAWN).unlink(missing_ok=True)


def _files(folder: Traversable, inside: str = "") -> Iterator[tuple[str, Traversable]]:
    """What the page is made of: its own scripts, and KaTeX and Mermaid, each in a folder with its licence."""
    for one in folder.iterdir():
        if one.name.startswith((".", "_")):
            continue
        if one.is_dir():
            yield from _files(one, f"{inside}{one.name}/")
        else:
            yield inside + one.name, one


def write_people(root: Path, people: Mapping[str, Mapping[str, Sequence[str]]]) -> int:
    """Which names in a vault are those of somebody that the box has a page of: `{vault: {name: [what they are called, the page]}}`."""
    return write_text(root / FOLDER / "data" / "people.js", call("people", people))


def write_page(root: Path, vaults: Sequence[Vault], box: Optional[str] = None) -> int:
    """The page itself, its scripts, and the list of vaults. `box`: the name of the box around it, to whose page it leads back.
    What was there of vaults that are none of these goes."""
    written = 0
    app = root / FOLDER / "app"
    files = dict(_files(resources.files("caixa.obsidian") / "page"))
    written += write_bytes(root / "index.html", files.pop("index.html").read_bytes())
    for name, one in files.items():
        written += write_bytes(app / name, one.read_bytes())
    for old in [one for one in app.rglob("*") if one.is_file() and one.relative_to(app).as_posix() not in files]:
        old.unlink()
    said = {"box": box, "vaults": [{"key": one.key, "name": one.name, **one.about} for one in vaults]}
    written += write_text(root / FOLDER / "data" / "vaults.js", call("vaults", said))
    if not (root / FOLDER / "data" / "people.js").is_file():
        written += write_people(root, {})
    for folder in (root / FOLDER / "data").iterdir():
        if folder.is_dir() and folder.name not in {one.key for one in vaults}:
            shutil.rmtree(folder)
    return written
