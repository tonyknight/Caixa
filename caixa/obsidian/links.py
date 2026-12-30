"""Where a link leads (Rules, section 3): the notes of a vault, by path and by name."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable, Optional, Sequence

#: The endings of what Obsidian opens besides notes. Such a file is not in the box.
FILES = frozenset("avif bmp gif jpeg jpg png svg webp flac m4a mp3 ogg wav webm 3gp mkv mov mp4 ogv pdf canvas base".split())


def folded(name: str) -> str:
    """A name as it is compared: without regard to capitals, and to how its accents are encoded."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", name).casefold())


def address(path: str) -> str:
    """A note's path without its ending."""
    return path[:-3] if path[-3:].lower() == ".md" else path


def last(target: str) -> str:
    """The name of the note that a link means, without the folders."""
    return address(target.rstrip("/").rsplit("/", 1)[-1])


def is_file(target: str) -> bool:
    """Whether a link that leads to no note is one to a file."""
    name = target.rsplit("/", 1)[-1]
    return "." in name and name.rsplit(".", 1)[1].strip().lower() in FILES


class Places:
    """The notes of a vault. `find` says which one a link leads to."""

    def __init__(self, paths: Iterable[str]) -> None:
        self._paths: dict[str, list[str]] = {}
        self._names: dict[str, list[tuple[str, str]]] = {}
        for path in sorted(paths):
            key = folded(address(path))
            self._paths.setdefault(key, []).append(path)
            self._names.setdefault(key.rsplit("/", 1)[-1], []).append((key, path))

    def find(self, target: str, source: str) -> Optional[str]:
        """The path of the note that `target` leads to from the note `source`; `None` when it was never written. Without a
        target, a link stays in its note."""
        target = target.strip()
        if not target:
            return source
        folder = source.rpartition("/")[0]
        for wanted in (target, address(target)) if address(target) != target else (target,):
            found = self._find(wanted, folder)
            if found:
                return found
        return None

    def _find(self, target: str, folder: str) -> Optional[str]:
        if target.startswith(("./", "../")):
            return self._at(_joined(folder, target), target)
        if target.startswith("/"):
            return self._at(target.strip("/"), target)
        there = self._at(target, target) or self._at(f"{folder}/{target}" if folder else target, target)
        if there:
            return there
        key = folded(target)
        near, own = [], folded(folder)
        for whole, path in self._names.get(key.rsplit("/", 1)[-1], ()):
            if whole.endswith(f"/{key}"):
                near.append((whole.rpartition("/")[0] != own, whole.count("/"), path))
        return min(near)[2] if near else None

    def _at(self, place: Optional[str], written: str) -> Optional[str]:
        """The note at this very path; of two that differ in capitals only, the one that is written so."""
        same = self._paths.get(folded(place), []) if place else []
        name = written.rsplit("/", 1)[-1]
        return next((path for path in same if address(path).rsplit("/", 1)[-1] == name), same[0] if same else None)


def _joined(folder: str, target: str) -> Optional[str]:
    parts = folder.split("/") if folder else []
    for part in target.split("/"):
        if part == "..":
            if not parts:
                return None
            parts.pop()
        elif part not in (".", ""):
            parts.append(part)
    return "/".join(parts)


# --- places in a note ---

_SIGNS = re.compile(r"[^\w]+|_")


def _heading(text: str) -> str:
    return " ".join(_SIGNS.sub(" ", folded(text)).split())


def heading(headings: Sequence[tuple[int, str]], place: str) -> Optional[int]:
    """Which of a note's headings `Costs#2020` leads to: the number of `2020` below `Costs`."""
    at, level, found = 0, 0, None
    for wanted in filter(None, (_heading(part) for part in place.split("#"))):
        for number in range(at, len(headings)):
            deep, text = headings[number]
            if found is not None and deep <= level:
                return None
            if _heading(text) == wanted:
                at, level, found = number + 1, deep, number
                break
        else:
            return None
    return found
