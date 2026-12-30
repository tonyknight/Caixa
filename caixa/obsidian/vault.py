"""What is in a vault, and what stays out of it (Istanbul/Obsidian, D5, D7, D9; Rules, section 1)."""

from __future__ import annotations

import json
import os
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .dates import USUAL

#: Obsidian's own folder in a vault.
SETTINGS = ".obsidian"
#: How the name ends that a Mac gives a note which it keeps only in iCloud.
IN_ICLOUD = ".md.icloud"


@dataclass
class Contents:
    """`notes` are paths in the vault, with `/` between folders."""

    notes: list[str] = field(default_factory=list)
    others: Counter[str] = field(default_factory=Counter)  # how many files by their ending, in small letters
    links: list[str] = field(default_factory=list)  # links of the file system, which can lead anywhere
    unreadable: dict[str, str] = field(default_factory=dict)  # path of a note or a folder, and why
    vaults: list[str] = field(default_factory=list)  # folders in it that are vaults of their own


@dataclass(frozen=True)
class Settings:
    strict: bool = False  # a single line break is a space
    daily: str = USUAL  # what daily notes are called


def is_note(path: str) -> bool:
    """Whether a file of this path is a note that comes in."""
    parts = path.split("/")
    return path.lower().endswith(".md") and not any(part.startswith(".") for part in parts)


def ending(path: str) -> str:
    return os.path.splitext(path)[1][1:].lower()


def scan(folder: Path) -> Contents:
    found = Contents()

    def failed(error: OSError) -> None:
        found.unreadable[_inside(str(error.filename), folder)] = error.strerror or str(error)

    for at, folders, files in os.walk(folder, onerror=failed):
        here = _inside(at, folder)
        inside = f"{here}/" if here else ""
        if here and SETTINGS in folders:
            found.vaults.append(here)
        found.links += [inside + name for name in folders if not name.startswith(".") and os.path.islink(os.path.join(at, name))]
        folders[:] = [name for name in folders if not name.startswith(".")]
        for name in files:
            if name.startswith("."):
                if name.lower().endswith(IN_ICLOUD):  # (`.Boat.md.icloud` stands for `Boat.md`)
                    found.unreadable[inside + name[1 : -len(".icloud")]] = "it is in iCloud, and not on this computer yet"
                continue
            path = inside + name
            if not _is_text(path):
                found.unreadable[path.encode("utf-8", "replace").decode()] = "its name is not text"
            elif os.path.islink(os.path.join(at, name)):
                found.links.append(path)
            elif is_note(path):
                found.notes.append(path)
            else:
                found.others[ending(name)] += 1
    for names in (found.notes, found.links, found.vaults):
        names.sort()
    return found


def _inside(path: str, folder: Path) -> str:
    inside = os.path.relpath(path, folder)
    return "" if inside == "." else inside.replace(os.sep, "/")


def _is_text(path: str) -> bool:
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:  # (bytes that are no name in UTF-8)
        return False
    return True


def settings(folder: Path) -> Settings:
    strict = _said(folder / SETTINGS / "app.json").get("strictLineBreaks") is True
    form = _said(folder / SETTINGS / "daily-notes.json").get("format")
    return Settings(strict, form if isinstance(form, str) and form.strip() else USUAL)


def _said(path: Path) -> dict[str, Any]:
    try:
        said = json.loads(path.read_text("utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return {}
    return said if isinstance(said, dict) else {}


def names(paths: Iterable[str], most: int = 10) -> str:
    """Some of these, for a sentence."""
    shown = list(paths)
    more = f" and {len(shown) - most:,} more" if len(shown) > most else ""
    return ", ".join(shown[:most]) + more
