"""The box's audio on the box's own pages (Phase1-QaudioIntegration, D15, D16, D18): the group Audio in the left bar, a card
for each vault on the dashboard, and the way back from the player to the box.

The player is qaudio's. What is said here comes from `qaudio.commands.about`; without qaudio, or with a vault it cannot
read, the entry stays, as the player opens all the same, and says no numbers.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable, Optional
from urllib.parse import quote

from caixa import audio, requirements
from caixa.audio import names
from caixa.box import Box

if TYPE_CHECKING:
    from qaudio.commands import About

#: The box's index, from a vault's folder.
INDEX = "../../index.html"


def about(vault: Path) -> Optional["About"]:
    """What a vault holds; None when it cannot be asked."""
    if requirements.missing(["qaudio"]):
        return None
    from qaudio import commands

    try:
        return commands.about(vault)
    except (commands.QaudioError, OSError):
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


def sources(box: Box) -> list[dict[str, Any]]:
    """The vaults as sources of the box, for its dashboard. They have no months, so they are not in its timeline: a song's
    year is when it came out, not a day of this person's life."""
    found = []
    for number, (vault, held) in enumerate(_shown(box), 1):
        if held is None:
            continue
        kind = names.kind(held)
        what = names.holds(held, playlists=False)
        found.append(
            {
                "name": vault.name, "slug": f"{audio.SLUG}-{number}", "items": held.recordings, "files": held.recordings,
                "bytes": held.bytes, "months": {}, "first": "", "last": "", "href": address(vault.name),
                "line": f"{kind[:1].upper()}{kind[1:]}: {what} · {long(held.seconds)} · {size(held.bytes)}",
            }
        )  # fmt: skip
    return found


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
