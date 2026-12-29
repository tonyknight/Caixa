"""The kinds of vaults that a box can have, by the importer that brings each."""

from __future__ import annotations

from caixa.audio import AUDIO
from caixa.vaults import Vaults
from caixa.video import VIDEO

KINDS: dict[str, Vaults] = {one.key: one for one in (AUDIO, VIDEO)}
#: Their folders in the box.
FOLDERS = tuple(one.folder for one in KINDS.values())

__all__ = ["FOLDERS", "KINDS"]
