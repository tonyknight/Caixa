"""The box's audio and videos in the box's find box (Istanbul/Phase1-QaudioIntegration, D17; Istanbul/QVideo, D36): a row for each
artist, album and song, say, or each video, person and day, that opens the page of the vaults there. A result says which
vault it is in.

The facts stay in the vaults. What is written here is drawn from them with the index, in its pieces by letter, so that they
are found from the folder too.
"""

from __future__ import annotations

import traceback
from pathlib import Path
from typing import Any, Callable, Iterable

from caixa.box import Box
from caixa.vaults import Vaults, pages
from caixa.vaults.kinds import KINDS


class In:
    """A vault, for its rows: how what is in it is led to, and what stands beneath it."""

    def __init__(self, kind: Vaults, vault: Path, held: Any) -> None:
        self.kind, self.vault, self.held = kind, vault, held
        self._at = pages.address(kind, vault.name)

    def there(self, link: str) -> str:
        """A link in the vault, for the page above them all."""
        return f"{self._at}&{link.partition('#')[2]}"

    def under(self, *parts: Any) -> str:
        return " · ".join(str(part) for part in (*parts, self.vault.name) if part)


def rows(box: Box) -> list[dict[str, Any]]:
    """The find box's rows for the box's vaults of every kind."""
    from caixa.audio.find import found as in_audio
    from caixa.video.find import found as in_videos

    of: dict[str, Callable[[In], Iterable[dict[str, Any]]]] = {
        "audio": in_audio,
        "video": in_videos,
    }
    return [row for name, kind in KINDS.items() for row in rows_of(kind, box, of[name])]


def rows_of(
    kind: Vaults, box: Box, found: Callable[[In], Iterable[dict[str, Any]]]
) -> list[dict[str, Any]]:
    if not kind.there(box) or not kind.installed:
        return []
    all_of_them: list[dict[str, Any]] = []
    for vault, held in pages.shown(kind, box):
        if held is None:
            continue
        try:
            all_of_them += list(found(In(kind, vault, held)))
        except (kind.error, OSError):
            continue
        except (
            Exception
        ):  # whatever it is, the pages are drawn without these rows (the job's log has it)
            traceback.print_exc()
    return all_of_them


__all__ = ["In", "rows", "rows_of"]
