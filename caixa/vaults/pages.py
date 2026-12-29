"""The box's audio and videos on the box's own pages (Istanbul/Phase1-QaudioIntegration, D15, D16, D18; Istanbul/QVideo, D36):
the groups Audio and Video in the left bar, and one card for all of each on the dashboard with its part of the years.

The pages of the vaults are the tools'. What is said here comes from `about` of their `commands`; without the tool, or with a
vault it cannot read, the entry stays, as the page opens all the same, and says no numbers.
"""

from __future__ import annotations

import traceback
from collections import Counter
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from caixa.box import Box
from caixa.dashboard import _day
from caixa.vaults import INDEX, Vaults
from caixa.vaults.kinds import KINDS
from caixa.vaults.names import listed, plural


def about(kind: Vaults, vault: Path) -> Optional[Any]:
    """What a vault holds; None when it cannot be asked. Whatever is wrong with it, the box's pages are drawn: changes to
    people wait for them."""
    if not kind.installed:
        return None
    try:
        return kind.commands.about(vault)
    except (kind.error, OSError):
        return None
    except Exception:  # (the job's log has it)
        traceback.print_exc()
        return None


def address(kind: Vaults, vault: str) -> str:
    """The page of these vaults at one of them, from the box."""
    return f"{kind.folder}/index.html#vault={quote(vault, safe='')}"


def shown(kind: Vaults, box: Box) -> list[tuple[Path, Optional[Any]]]:
    """The vaults that the pages speak of. One with nothing in it yet is none of them."""
    if not (kind.root(box) / "index.html").is_file():
        return []
    found = [(one, about(kind, one)) for one in kind.vaults(box)]
    return [(one, held) for one, held in found if held is None or kind.count(held)]


def links(box: Box) -> list[dict[str, Any]]:
    """The groups in the left bar, for each kind that the box has."""
    return [group for kind in KINDS.values() for group in links_of(kind, box)]


def links_of(kind: Vaults, box: Box) -> list[dict[str, Any]]:
    """The group of one kind: each vault, and how many songs, episodes or videos it has."""
    entries: list[dict[str, Any]] = []
    for vault, held in shown(kind, box):
        entry: dict[str, Any] = {"label": vault.name, "href": address(kind, vault.name)}
        entries.append(entry if held is None else {**entry, "count": kind.count(held)})
    return [{"group": kind.folder, "links": entries}] if entries else []


def long(seconds: float) -> str:
    """How long all of it plays: "12 days 4 h", "4 h 27 min", "3 min"."""
    minutes = max(1, round(seconds / 60))
    hours, minutes = divmod(minutes, 60)
    days, over = divmod(hours, 24)
    if days:
        return plural(days, "day", "days") + (f" {over} h" if over else "")
    return f"{hours:,} h {minutes} min" if hours else f"{minutes} min"


def size(count: int) -> str:
    """How much room it takes, as the dashboard says it of the whole box."""
    value = float(count)
    for unit in ("bytes", "KB", "MB", "GB"):
        if value < 1024:
            return f"{value:,.0f} {unit}" if unit == "bytes" else f"{value:,.1f} {unit}"
        value /= 1024
    return f"{value:,.1f} TB"


def _holds(kind: Vaults, held: list[Any]) -> str:
    """What is in the vaults: of one, its artists, albums and songs, say; of several, how many songs and how many episodes."""
    if len(held) == 1:
        return kind.holds(held[0], playlists=False)
    items: Counter[tuple[str, str]] = Counter()
    for one in held:
        items[tuple(one.words[kind.item])] += kind.count(one)
    return f"{listed(plural(many, *words) for words, many in items.items())} in {len(held)} vaults"


def sources(box: Box) -> list[dict[str, Any]]:
    """All the box's audio as one source of it, for its dashboard, whatever the vaults hold: a card, and a part of the years; and
    all of its videos as another."""
    return [source for kind in KINDS.values() for source in sources_of(kind, box)]


def sources_of(kind: Vaults, box: Box) -> list[dict[str, Any]]:
    """The source of one kind. The day of each thing is the one its tool files it by: when a song or an episode first came out, or
    was on the air; when a video came out, or was taken."""
    there = [(vault, held) for vault, held in shown(kind, box) if held is not None]
    if not there:
        return []
    vaults = [held for _, held in there]
    many, size_of_all = sum(map(kind.count, vaults)), sum(one.bytes for one in vaults)
    told = [
        getattr(one, "months", {}) for one in vaults
    ]  # (a tool older than this Caixa tells of none)
    days = [day for one in told for day in one]
    months: Counter[str] = Counter()
    for one in told:
        for day, count in one.items():  # (where only the year is known, its first)
            months[_day(day, False)[:7]] += count
    line = [_holds(kind, vaults), long(sum(one.seconds for one in vaults)), size(size_of_all)]
    return [
        {
            "name": kind.folder, "slug": kind.key, "items": many, "files": many, "bytes": size_of_all, "months": dict(months),
            "first": min((_day(day, False) for day in days), default=""), "last": max((_day(day, True) for day in days), default=""),
            "href": address(kind, there[0][0].name) if len(there) == 1 else f"{kind.folder}/{Path(INDEX).name}", "line": " · ".join(line),
        }
    ]  # fmt: skip


__all__ = [
    "about",
    "address",
    "links",
    "links_of",
    "long",
    "shown",
    "size",
    "sources",
    "sources_of",
]
