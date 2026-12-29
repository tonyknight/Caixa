"""The kinds of vaults that a box can have, by the importer that brings each."""

from __future__ import annotations

from typing import TYPE_CHECKING

from caixa.audio import AUDIO
from caixa.vaults import Vaults
from caixa.video import VIDEO

if TYPE_CHECKING:
    from caixa.box import Box

KINDS: dict[str, Vaults] = {one.key: one for one in (AUDIO, VIDEO)}
#: Their folders in the box.
FOLDERS = tuple(one.folder for one in KINDS.values())


def there(box: "Box") -> bool:
    """Whether the box has audio or videos."""
    return any(one.there(box) for one in KINDS.values())


__all__ = ["FOLDERS", "KINDS", "there"]
