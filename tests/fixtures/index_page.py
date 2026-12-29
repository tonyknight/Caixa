"""Reading the box's index and its find index, as the page does it."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

from chattr import find as pieces


def bar(page: str) -> str:
    """The left bar."""
    return page.split('<nav class="sidebar"', 1)[1].split("</nav>", 1)[0]


def cards(page: str) -> dict[str, tuple[str, str, str]]:
    """The dashboard's cards that lead somewhere: a name, and its address, its number and its line."""
    found = re.findall(
        r'<a class="ov-box ov-source" href="([^"]*)"><span class="k">([^<]*)</span><b>([^<]*)</b>'
        r'<span class="line">([^<]*)</span>',
        page,
    )
    return {
        html.unescape(name): (link, count, html.unescape(line)) for link, name, count, line in found
    }


def piece(file: Path) -> list[dict[str, Any]]:
    text = file.read_text(encoding="utf-8")
    return json.loads(text[len("Caixa.piece(") : -3])["rows"]


def under(box: Path, letter: str) -> list[dict[str, Any]]:
    """What the page finds under a letter, as it reads it from the folder."""
    names = [
        name
        for row in piece(box / ".data" / "find-1.js")
        if row["l"] == letter
        for name in row["p"]
    ]
    return [row for name in names for row in piece(box / name)]


def find_letter(title: str) -> str:
    """A letter that a title is under: that of its last word (which is not one of the small ones here)."""
    return pieces.letter(title.split()[-1])
