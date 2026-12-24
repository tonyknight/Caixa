"""Nested tags, such as Places > Portugal > Lisbon, as six programs write them (Schema, 5.6)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from xml.etree import ElementTree

SEPARATOR = "|"
STAND_IN = "\u00a6"  # for a separator inside a level's own name


@dataclass(frozen=True)
class Nested:
    """A tag's levels from the top down, and how it was written."""

    levels: tuple[str, ...]
    scheme: str
    as_written: str

    @property
    def path(self) -> str:
        return SEPARATOR.join(self.levels)


def clean(value: object) -> str:
    """Text as the database keeps it: composed, with no blanks or NULs around it."""
    text = str(value).replace("\0", "").encode("utf-8", "replace").decode("utf-8")
    return unicodedata.normalize("NFC", text).strip(" \t\r\n\u00a0\ufeff")


def read(value: object, scheme: str, separator: str) -> list[Nested]:
    """The tags in one program's list."""
    found = []
    for one in value if isinstance(value, list) else [] if value is None else [value]:
        written = clean(one)
        if separator == "xml":
            found += _acdsee(written, scheme)
            continue
        escaped = re.escape(separator)
        levels = [
            clean(level.replace("\\" + separator, separator)).replace(SEPARATOR, STAND_IN)
            for level in re.split(rf"(?<!\\){escaped}", written)
        ]
        levels = [level for level in levels if level]
        if levels:
            found.append(Nested(tuple(levels), scheme, written))
    return list(dict.fromkeys(found))


def _acdsee(written: str, scheme: str) -> list[Nested]:
    """ACDSee nests `<Category Assigned="1">name…</Category>`; the deepest assigned ones count."""
    try:
        top = ElementTree.fromstring(written)
    except ElementTree.ParseError:
        return []

    def below(node: ElementTree.Element, levels: tuple[str, ...]) -> list[Nested]:
        name = clean(node.text or "").replace(SEPARATOR, STAND_IN)
        here = levels + ((name,) if name else ())
        found = [one for child in node.findall("Category") for one in below(child, here)]
        if not found and name and node.get("Assigned") == "1":
            found = [Nested(here, scheme, SEPARATOR.join(here))]
        return found

    return [one for node in top.iter() if node is top for child in node for one in below(child, ())]
