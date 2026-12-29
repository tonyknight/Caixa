"""The pages of vaults at Caixa's own address (Istanbul/Phase1-QaudioIntegration, D20, D21; Istanbul/QVideo, D38).

Caixa gives out the files and looks at who asks; the page, its policy, and what a person does in it are the tool's. The page
above the vaults is served, and each vault's own too.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple, Optional
from urllib.parse import quote

from caixa.vaults import Vaults
from caixa.vaults.kinds import KINDS

if TYPE_CHECKING:
    from caixa.box import Box

#: The most that a page sends at once, in bytes: a playlist of hundreds of thousands (the tools' `LARGEST_CHANGE`).
LARGEST = 1 << 25


class Asked(NamedTuple):
    """Whose page sends a change."""

    kind: str
    vault: str


class Players:
    """The tools' side of it, for as long as the box is served."""

    def __init__(self, read_only: bool) -> None:
        self.read_only = read_only
        self._made: dict[str, Any] = {}

    def of(self, kind: Vaults) -> Optional[Any]:
        """That of one tool; None when it is not installed."""
        if kind.key not in self._made:
            self._made[kind.key] = (
                kind.commands.Player(read_only=self.read_only, around=True)
                if kind.installed
                else None
            )  # (the box is served whole: the way back leads to its index)
        return self._made[kind.key]

    def page(self, box: "Box", file: Path, address: str) -> Optional[Any]:
        """The page of vaults as it is to be sent, when `file` is one and the box is served at `address`; None for any other
        file."""
        if file.suffix != ".html":
            return None
        for kind in KINDS.values():
            above, folder = kind.root(box).resolve(), file.parent
            if folder not in (above, *(above / one.name for one in kind.vaults(box))):
                continue
            player = self.of(kind)
            if player is None:
                return None
            inside = "" if folder == above else f"{quote(folder.name, safe='')}/"
            said = player.page(folder, f"{address}{kind.folder}/{inside}")
            return said if said is not None and said.file == file.name else None
        return None

    def change(
        self, kind: Vaults, box: "Box", name: str, body: bytes
    ) -> tuple[int, dict[str, Any]]:
        """Keep what a person did in the page, in the vault of this name."""
        vault = next((one for one in kind.vaults(box) if one.name == name), None)
        player = self.of(kind)
        if vault is None or player is None:
            return 404, {"wrong": f"The box has no vault {name}."}
        said: tuple[int, dict[str, Any]] = player.change(vault, body)
        return said


def asked(path: str) -> Optional[Asked]:
    """The vault whose page sends changes to this address, from the box; None for any other address."""
    parts = path.split("/")
    for kind in KINDS.values():
        if len(parts) == 4 and parts[0] == kind.folder and parts[2:] == [kind.own, "changes"]:
            return Asked(kind.key, parts[1])
    return None


def media_type(file: Path, folder: str) -> Optional[str]:
    """What a browser calls a file in a vault, by what is in it; None when it is nothing to play. `folder` is the one of the
    box that it lies in."""
    kind = next((one for one in KINDS.values() if one.folder == folder), None)
    if kind is None or not kind.installed:
        return None
    try:
        said: Optional[str] = kind.commands.media_type(file)
        return said
    except OSError:
        return None


__all__ = ["Asked", "LARGEST", "Players", "asked", "media_type"]
