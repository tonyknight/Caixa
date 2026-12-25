"""The box's photos on the box's own pages (Phase1-QfotoIntegration, D12, D13): their entry in the left
bar, their card on the dashboard, and the gallery's way back to the box.

The gallery is qfoto's. What is said here comes from `qfoto.commands.about`; without qfoto, or with a
library it cannot read, the entry stays, as the gallery opens all the same, and says no numbers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional

from caixa import photos, requirements
from caixa.box import Box

if TYPE_CHECKING:
    from qfoto.commands import About

NAME = "Photos"
INDEX = "../index.html"  # the box's, as the gallery links to it


def about(box: Box) -> Optional["About"]:
    """What the box's library holds; None when there is none, or it cannot be asked."""
    if not photos.there(box) or requirements.missing(["qfoto"]):
        return None
    from qfoto import commands

    try:
        return commands.about(photos.root(box))
    except (commands.QfotoError, OSError):
        return None


def gallery(box: Box, held: Optional["About"]) -> Optional[str]:
    """The gallery's page, from the box; None when there is none."""
    if held is not None and held.page:
        return f"{photos.FOLDER}/{held.page}"
    page = photos.root(box) / "index.html"
    return f"{photos.FOLDER}/index.html" if held is None and photos.there(box) and page.is_file() else None


def links(box: Box) -> list[dict[str, Any]]:
    """The entry in the left bar: beside Group Texts and Mail, in no group of its own."""
    held = about(box)
    href = gallery(box, held)
    if href is None or (held is not None and not held.photos + held.videos):
        return []
    link: dict[str, Any] = {"label": NAME, "href": href}
    if held is not None:
        link["count"] = held.photos + held.videos
    return [{"group": "", "links": [link]}]


def _day(said: Optional[str], last: bool) -> str:
    """`2023-07-04`, or as much of a date as is known, as its first or its last day."""
    text = said or ""
    if len(text) == 4:
        return f"{text}-12-31" if last else f"{text}-01-01"
    if len(text) == 7:
        return f"{text}-28" if last else f"{text}-01"
    return text


def source(box: Box) -> Optional[dict[str, Any]]:
    """The photos as a source of the box, for its dashboard: how many, which years, how many people."""
    held = about(box)
    many = held.photos + held.videos if held else 0
    if held is None or not many:
        return None
    line = []
    if held.first and held.last:
        years = (held.first[:4], held.last[:4])
        line.append(years[0] if years[0] == years[1] else "–".join(years))
    if held.people:
        line.append("1 person" if held.people == 1 else f"{held.people:,} people")
    if held.videos:
        line.append("1 video" if held.videos == 1 else f"{held.videos:,} videos")
    months: dict[str, int] = {}
    for month, count in held.months.items():  # (where only the year is known, its first)
        month = month if len(month) == 7 else f"{month[:4]}-01"
        months[month] = months.get(month, 0) + count
    return {
        "name": NAME, "slug": "photos", "items": many, "files": many, "bytes": held.bytes,
        "months": months, "first": _day(held.first, False), "last": _day(held.last, True),
        "line": " · ".join(line), "href": gallery(box, held) or "",
    }  # fmt: skip


def lead_back(box: Box) -> None:
    """The gallery's way back leads to the box. Who is who in the photos stays as it is said there."""
    if not photos.there(box) or requirements.missing(["qfoto"]):
        return
    from qfoto import commands

    people, before = commands.read_people(photos.root(box))
    back = commands.Back(box.name, INDEX)
    if before != back:
        commands.write_people(photos.root(box), people, back)


__all__ = ["about", "gallery", "lead_back", "links", "source"]
