"""qaudio's player at Caixa's own address (Istanbul/Phase1-QaudioIntegration, D20, D21).

Caixa gives out the files and looks at who asks; the page, its policy, and what a person does in it are qaudio's. The page above
the vaults is served, and each vault's own too.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional
from urllib.parse import quote

from caixa import audio, requirements

if TYPE_CHECKING:
    from qaudio.commands import Page, Player

    from caixa.box import Box

#: The most that a page sends at once, in bytes: a playlist of hundreds of thousands (qaudio's `LARGEST_CHANGE`).
LARGEST = 1 << 25


def make(read_only: bool) -> Optional["Player"]:
    """qaudio's side of it, for as long as the box is served; None without qaudio."""
    if requirements.missing(["qaudio"]):
        return None
    from qaudio import commands

    return commands.Player(
        read_only=read_only, around=True
    )  # (the box is served whole: the way back leads to its index)


def asked(path: str) -> Optional[str]:
    """The vault whose page sends changes to this address, from the box; None for any other address."""
    parts = path.split("/")
    if len(parts) == 4 and parts[0] == audio.FOLDER and parts[2:] == [audio.OWN, "changes"]:
        return parts[1]
    return None


def page(player: Optional["Player"], box: "Box", file: Path, address: str) -> Optional["Page"]:
    """The player's page as it is to be sent, when `file` is one and the box is served at `address`; None for any other file."""
    above = audio.root(box).resolve()
    folder = file.parent
    if (
        player is None
        or file.suffix != ".html"
        or folder not in (above, *(above / one.name for one in audio.vaults(box)))
    ):
        return None
    inside = "" if folder == above else f"{quote(folder.name, safe='')}/"
    said = player.page(folder, f"{address}{audio.FOLDER}/{inside}")
    return said if said is not None and said.file == file.name else None


def change(
    player: Optional["Player"], box: "Box", name: str, body: bytes
) -> tuple[int, dict[str, Any]]:
    """Keep what a person did in the player, in the vault of this name."""
    vault = next((one for one in audio.vaults(box) if one.name == name), None)
    if vault is None or player is None:
        return 404, {"wrong": f"The box has no vault {name}."}
    return player.change(vault, body)


def media_type(file: Path) -> Optional[str]:
    """What a browser calls a file of audio in a vault, by what is in it; None when it is none."""
    if requirements.missing(["qaudio"]):
        return None
    from qaudio import commands

    try:
        return commands.media_type(file)
    except OSError:
        return None


__all__ = ["LARGEST", "asked", "change", "make", "media_type", "page"]
