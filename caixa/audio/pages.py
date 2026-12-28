"""The box's audio on the box's own pages (Phase1-QaudioIntegration, D15, D16, D18): the group Audio in the left bar, one card
for all of it on the dashboard with its part of the years, and the way back from the player to the box.

The player is qaudio's. What is said here comes from `qaudio.commands.about`; without qaudio, or with a vault it cannot
read, the entry stays, as the player opens all the same, and says no numbers.
"""

from __future__ import annotations

import traceback
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable, Optional
from urllib.parse import quote

from caixa import audio, requirements
from caixa.audio import names
from caixa.box import Box
from caixa.dashboard import _day

if TYPE_CHECKING:
    from qaudio.commands import About

#: The box's index, from a vault's folder.
INDEX = "../../index.html"


def about(vault: Path) -> Optional["About"]:
    """What a vault holds; None when it cannot be asked. Whatever is wrong with it, the box's pages are drawn: changes to
    people wait for them."""
    if requirements.missing(["qaudio"]):
        return None
    from qaudio import commands

    try:
        return commands.about(vault)
    except (commands.QaudioError, OSError):
        return None
    except Exception:  # (the job's log has it)
        traceback.print_exc()
        return None


def address(vault: str) -> str:
    """The player at one vault, from the box."""
    return f"{audio.FOLDER}/index.html#vault={quote(vault, safe='')}"


def _shown(box: Box) -> list[tuple[Path, Optional["About"]]]:
    """The vaults that the pages speak of. One without a song yet is none of them."""
    if not (audio.root(box) / "index.html").is_file():
        return []
    found = [(one, about(one)) for one in audio.vaults(box)]
    return [(one, held) for one, held in found if held is None or held.recordings]


def links(box: Box) -> list[dict[str, Any]]:
    """The group in the left bar: each vault, and how many songs or episodes it has."""
    entries: list[dict[str, Any]] = []
    for vault, held in _shown(box):
        entry: dict[str, Any] = {"label": vault.name, "href": address(vault.name)}
        entries.append(entry if held is None else {**entry, "count": held.recordings})
    return [{"group": audio.FOLDER, "links": entries}] if entries else []


def long(seconds: float) -> str:
    """How long all of it plays: "12 days 4 h", "4 h 27 min", "3 min"."""
    minutes = max(1, round(seconds / 60))
    hours, minutes = divmod(minutes, 60)
    days, over = divmod(hours, 24)
    if days:
        return names.plural(days, "day", "days") + (f" {over} h" if over else "")
    return f"{hours:,} h {minutes} min" if hours else f"{minutes} min"


def size(count: int) -> str:
    """How much room it takes, as the dashboard says it of the whole box."""
    value = float(count)
    for unit in ("bytes", "KB", "MB", "GB"):
        if value < 1024:
            return f"{value:,.0f} {unit}" if unit == "bytes" else f"{value:,.1f} {unit}"
        value /= 1024
    return f"{value:,.1f} TB"


def _holds(held: list["About"]) -> str:
    """What is in the vaults: of one, its artists, albums and songs; of several, how many songs and how many episodes."""
    if len(held) == 1:
        return names.holds(held[0], playlists=False)
    kinds: Counter[tuple[str, str]] = Counter()
    for one in held:
        kinds[one.words["recording"]] += one.recordings
    return f"{names.listed(names.plural(many, *words) for words, many in kinds.items())} in {len(held)} vaults"


def sources(box: Box) -> list[dict[str, Any]]:
    """All the box's audio as one source of it, for its dashboard, whatever the vaults hold: a card, and a part of the years.
    The day of a song or an episode is the one qaudio files it by: when it first came out, or was on the air."""
    shown = [(vault, held) for vault, held in _shown(box) if held is not None]
    if not shown:
        return []
    vaults = [held for _, held in shown]
    many, size_of_all = sum(one.recordings for one in vaults), sum(one.bytes for one in vaults)
    told = [getattr(one, "months", {}) for one in vaults]  # (a qaudio older than this Caixa tells of none)
    days = [day for one in told for day in one]
    months: Counter[str] = Counter()
    for one in told:
        for day, count in one.items():  # (where only the year is known, its first)
            months[_day(day, False)[:7]] += count
    line = [_holds(vaults), long(sum(one.seconds for one in vaults)), size(size_of_all)]
    return [
        {
            "name": audio.FOLDER, "slug": audio.SLUG, "items": many, "files": many, "bytes": size_of_all, "months": dict(months),
            "first": min((_day(day, False) for day in days), default=""), "last": max((_day(day, True) for day in days), default=""),
            "href": address(shown[0][0].name) if len(shown) == 1 else f"{audio.FOLDER}/index.html", "line": " · ".join(line),
        }
    ]  # fmt: skip


def lead_back(box: Box, vaults: Iterable[Path]) -> None:
    """Have these vaults' player show the box's name, and lead to its index. Part of the import that brings them, so that its
    undo does not take it for something a person did."""
    from qaudio import commands

    for vault in filter(audio.is_vault, vaults):
        try:
            names.when_free(commands.write_links, vault, {}, commands.Back(box.name, INDEX))
        except (commands.QaudioError, OSError):
            continue  # (it cannot be read: Settings says so)


__all__ = ["about", "address", "lead_back", "links", "long", "size", "sources"]
