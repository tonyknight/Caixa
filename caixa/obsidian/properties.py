"""The properties at the beginning of a note (Rules, section 2), read for data only.

YAML can say more than names and values: references that multiply, objects that run code. None of it is built here. The
values are made from the events of YAML's parser, one by one, and what is not a name, a text, a number, a tick or a
list of them makes the block unreadable, not the note."""

from __future__ import annotations

import json
import re
from typing import Any, Iterator, Optional

import yaml

#: Names that Obsidian has given up, and what they are now.
OLD_NAMES = {"tag": "tags", "alias": "aliases", "cssclass": "cssclasses"}
_BLOCK = re.compile(r"\A---[ \t]*\n(.*?)^---[ \t]*(?:\n|\Z)", re.S | re.M)
_LOADER: Any = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
_NUMBER = re.compile(r"-?(?:0|[1-9]\d{0,14})(?:\.\d{1,12})?")
_DEEPEST = 20


class Unreadable(ValueError):
    """A block that is no list of names and values."""


def split(text: str) -> tuple[dict[str, Any], str, str]:
    """A note's properties, its block when it cannot be read, and the rest of the note."""
    found = _BLOCK.match(text)
    if found is None:
        return {}, "", text
    said, rest = found.group(1), text[found.end() :]
    try:
        values = _read(said)
    except (Unreadable, ValueError, RecursionError, yaml.YAMLError):
        return {}, said, rest
    if values is None:  # (a line across the page, some words, and another line)
        return {}, "", text
    return values, "", rest


def get(properties: dict[str, Any], name: str) -> Any:
    """A property's value by its name, without regard to capitals, under its old name too."""
    old = [was for was, now in OLD_NAMES.items() if now == name]
    for one in (name, *old):
        for key, value in properties.items():
            if key.strip().casefold() == one and value not in (None, "", []):
                return value
    return None


def texts(value: Any, between: str) -> list[str]:
    """A property that is a list, or was once written as a text with these signs between its parts."""
    parts = re.split(between, value) if isinstance(value, str) else value if isinstance(value, list) else [value]
    return [str(part).strip() for part in parts if isinstance(part, (str, int, float)) and str(part).strip()]


def _read(said: str) -> Optional[dict[str, Any]]:
    if said.lstrip().startswith("{"):
        try:
            values = json.loads(said, parse_constant=_refuse)
            return {str(name): value for name, value in values.items()}
        except json.JSONDecodeError:
            pass
    events = iter(yaml.parse(said, Loader=_LOADER))
    first = next((event for event in events if not isinstance(event, (yaml.StreamStartEvent, yaml.DocumentStartEvent))))
    if isinstance(first, yaml.StreamEndEvent):
        return {}
    value = _build(first, events, 0)
    if any(isinstance(event, yaml.DocumentStartEvent) for event in events):
        raise Unreadable("more than one block")
    if value is None:
        return {}
    return value if isinstance(value, dict) else None


def _refuse(_constant: str) -> None:
    raise Unreadable("no number")


def _build(event: Any, events: Iterator[Any], depth: int) -> Any:
    if depth > _DEEPEST or isinstance(event, yaml.AliasEvent) or event.anchor or event.tag:
        raise Unreadable("references, objects, or too deep")
    if isinstance(event, yaml.ScalarEvent):
        return _plain(event.value) if event.style in (None, "") else event.value
    if isinstance(event, yaml.SequenceStartEvent):
        items = []
        while not isinstance(one := next(events), yaml.SequenceEndEvent):
            items.append(_build(one, events, depth + 1))
        return _link(items)
    made: dict[str, Any] = {}
    while not isinstance(one := next(events), yaml.MappingEndEvent):
        name = _build(one, events, depth + 1)
        if isinstance(name, (list, dict)):
            raise Unreadable("a name that is a list")
        made["" if name is None else str(name)] = _build(next(events), events, depth + 1)
    return made


def _link(items: list[Any]) -> Any:
    """`[[Boat]]` without quotes is a list in a list for YAML, and a link for everybody who wrote it."""
    if len(items) == 1 and isinstance(items[0], list) and items[0]:
        if all(isinstance(part, (str, int, float)) for part in items[0]):
            return f"[[{', '.join(str(part) for part in items[0])}]]"
    return items


def _plain(value: str) -> Any:
    """A value without quotes. Only what is read back as it was written becomes a number."""
    if value in ("", "~", "null"):
        return None
    if value in ("true", "false"):
        return value == "true"
    if _NUMBER.fullmatch(value):
        number = float(value) if "." in value else int(value)
        if str(number) == value:
            return number
    return value
