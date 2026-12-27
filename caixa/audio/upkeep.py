"""The vaults in Caixa's window: what is in each (Phase1-QaudioIntegration, D19, D22)."""

from __future__ import annotations

from typing import Any, Optional

from caixa import audio
from caixa.audio import names, pages
from caixa.box import Box


def held(box: Box) -> Optional[dict[str, Any]]:
    """What the window is to know: None for a box without audio, and else its vaults. One that cannot be read, as when its
    database is broken, has no `count`: then it can be rebuilt."""
    vaults = []
    for vault in audio.vaults(box):
        known = pages.about(vault)
        said: dict[str, Any] = {"name": vault.name, "type": None, "count": None, "holds": None}
        if known is not None:
            said.update(
                type=names.kind(known), count=known.recordings, holds=names.holds(known), missing=known.missing
            )  # fmt: skip
        vaults.append(said)
    return {"vaults": vaults} if vaults else None


__all__ = ["held"]
