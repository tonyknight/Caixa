"""What a note says: its properties, tags, links, headings, words, and when it was written (Istanbul/Obsidian, D20 to D24)."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Any, Optional

import nh3
from markdown_it.token import Token

from . import dates, properties
from .grammar import SILENT, WIKI, alt_of, html_name, name_of, parse, place_of, usual_words
from .links import address, folded, is_file

#: How much of a line is kept around a link.
AROUND = 240
#: Where the part of a drawing begins that only the plugin can read, and what the plugin writes above it.
_DRAWING = re.compile(r"^(?:%%\s*\n)?#{1,2} (?:Excalidraw Data|Text Elements|Drawing)[ \t]*$|^%%\s*\n#{1,2} Drawing", re.M)
_SWITCH = re.compile(r"^==.*EXCALIDRAW VIEW.*==.*$", re.M)


@dataclass(frozen=True)
class Link:
    """A link as it is written. `property`: the one it stands in."""

    target: str
    place: str
    shown: str
    embed: bool
    around: str
    property: Optional[str] = None


@dataclass
class Note:
    path: str
    title: str
    properties: dict[str, Any]
    broken: str  # the block of properties, when it could not be read
    aliases: list[str]
    tags: list[tuple[str, str]]  # as first written, and `text` or `property`
    links: list[Link]
    headings: list[tuple[int, str]]
    marks: list[str]
    words: str
    created: Optional[dates.When]
    drawing: bool
    strict: bool = False  # the vault takes a single line break for a space
    tokens: list[Token] = field(repr=False, default_factory=list)

    @property
    def text(self) -> str:
        """What the search finds it by."""
        return "\n".join(filter(None, (self.title, *self.aliases, self.words)))


def decoded(data: bytes) -> str:
    """The text of a file: UTF-8, line ends of any system."""
    return data.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def read(data: bytes, path: str, strict: bool = False) -> Note:
    """A note of the vault, from its file."""
    said, broken, body = properties.split(decoded(data))
    drawing = properties.get(said, "excalidraw-plugin") is not None
    if drawing:
        found = _DRAWING.search(body)
        body = _SWITCH.sub("", body[: found.start()] if found else body)
    tokens = parse(body, strict)
    reader = _Reader()
    reader.go(tokens)
    tags: dict[str, tuple[str, str]] = {}
    for name in properties.texts(properties.get(said, "tags"), r"[,\s]+"):
        name = name.lstrip("#").strip("/")
        if name and not name.isdecimal():
            tags.setdefault(folded(name), (name, "property"))
    for name in reader.tags:
        tags.setdefault(folded(name), (name, "text"))
    return Note(
        path=path,
        title=address(name_of(path)),
        properties=said,
        broken=broken,
        aliases=properties.texts(properties.get(said, "aliases"), ","),
        tags=list(tags.values()),
        links=_of_properties(said) + reader.links,
        headings=reader.headings,
        marks=reader.marks,
        words="\n".join(filter(None, (broken.strip(), reader.words()))),
        created=dates.written(said),
        drawing=drawing,
        strict=strict,
        tokens=tokens,
    )


def _of_properties(said: dict[str, Any]) -> list[Link]:
    return [link for name, value in said.items() for one in items(value) if (link := property_link(name, one)) is not None]


def items(value: Any) -> list[Any]:
    """What a property has: one thing, or several."""
    return value if isinstance(value, list) else [value]


def property_link(name: str, one: Any) -> Optional[Link]:
    """The link that a property is, or one of the things in it."""
    found = WIKI.fullmatch(one.strip()) if isinstance(one, str) else None
    target, place = place_of(found.group(2)) if found else ("", "")
    if found is None or not (target or place):
        return None
    return Link(target, place, found.group(3) or usual_words(target, place), False, name, name)


class _Reader:
    """Goes through a note's pieces once."""

    def __init__(self) -> None:
        self.links: list[Link] = []
        self.tags: list[str] = []
        self.headings: list[tuple[int, str]] = []
        self.marks: list[str] = []
        self._pieces: list[str] = []
        self._silent: Optional[str] = None  # the HTML whose words are left out until it ends

    def words(self) -> str:
        lines = (" ".join(line.split()) for line in "".join(self._pieces).split("\n"))
        return "\n".join(filter(None, lines))

    def go(self, tokens: list[Token]) -> None:
        level = cell = 0
        for token in tokens:
            if "mark" in token.meta:
                self.marks.append(token.meta["mark"])
            if token.type == "heading_open":
                level = int(token.tag[1])
            elif token.type in ("th_open", "td_open"):
                cell = 1
            elif token.type in ("th_close", "td_close"):
                cell = 0
            elif token.type == "inline":
                words = self._line(token.children or [])
                if level:
                    self.headings.append((level, " ".join(words.split())))
                    level = 0
                self._pieces.append(words + (" " if cell else "\n"))
            elif token.type in ("fence", "code_block", "math_block", "math_block_label"):
                self._pieces.append(token.content + "\n")
            elif token.type == "html_block":
                self._pieces.append(plain(token.content) + "\n")
            elif token.type == "tr_close":
                self._pieces.append("\n")

    def _line(self, children: list[Token]) -> str:
        """The words of a paragraph, and its links with the line that each stands in."""
        words = ""
        found: list[tuple[int, int, dict[str, Any], Optional[str]]] = []
        opened: Optional[tuple[int, dict[str, Any]]] = None
        for child in children:
            if child.type == "html_inline":
                self._html(child.content)
            elif self._silent:
                continue
            elif child.type == "wikilink":
                begins = len(words)
                note_shown = child.meta["embed"] and not is_file(child.meta["target"])
                words += "" if note_shown else child.content
                found.append((begins, len(words), child.meta, child.content))
            elif child.type == "image":
                name = alt_of(child) or name_of(child.meta.get("target", ""))
                begins = len(words)
                words += name
                if "link" in child.meta:
                    found.append((begins, len(words), child.meta, name))
            elif child.type == "link_open":
                opened = (len(words), child.meta) if "link" in child.meta else None
            elif child.type == "link_close":
                if opened:
                    found.append((opened[0], len(words), opened[1], None))
                opened = None
            elif child.type in ("softbreak", "hardbreak"):
                words += "\n"
            elif child.type == "tag":
                self.tags.append(child.content)
                words += f"#{child.content}"
            elif child.type in ("text", "code_inline", "math_inline", "math_inline_double", "text_special"):
                words += child.content
        for begins, ends, meta, shown in sorted(found, key=lambda one: one[2]["link"]):
            said = " ".join((words[begins:ends] if shown is None else shown).split())
            target, place = meta["target"], meta["place"]
            around = _around(words, begins, ends, said)
            self.links.append(Link(target, place, said or usual_words(target, place), meta["embed"], around))
        return words

    def _html(self, content: str) -> None:
        name = html_name(content)
        if name is None:
            return
        if self._silent is None and name[0] in SILENT and not name[1] and not content.endswith("/>"):
            self._silent = name[0]
        elif name == (self._silent, True):
            self._silent = None


def _around(words: str, begins: int, ends: int, shown: str) -> str:
    """The line that a link stands in, or as much of it as is wanted."""
    first = words.rfind("\n", 0, begins) + 1
    last = words.find("\n", ends)
    before = " ".join(words[first:begins].split()) + (" " if words[first:begins][-1:].isspace() else "")
    after = words[ends : last if last >= 0 else len(words)]
    after = (" " if after[:1].isspace() else "") + " ".join(after.split())
    line = f"{before}{shown}{after}".strip()
    if len(line) <= AROUND:
        return line
    room = max(0, AROUND - len(shown)) // 2
    head = before.lstrip()
    head = head if len(head) <= room else "\u2026" + head[-room:].partition(" ")[2]
    tail = after.rstrip()
    tail = tail if len(tail) <= room else tail[:room].rpartition(" ")[0] + "\u2026"
    return f"{head}{shown[:AROUND]}{tail}".strip()


def plain(source: str) -> str:
    """The words of some HTML."""
    return html.unescape(nh3.clean(source, tags=set(), clean_content_tags=set(SILENT)))
