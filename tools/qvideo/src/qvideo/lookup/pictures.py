"""Fetching the pictures of artists. They wait in `.qvideo/found/pictures/` until they are put in their place (`describe.py`)."""

from __future__ import annotations

import hashlib
from typing import Any

from qvideo.files import write_bytes
from qvideo.lookup import found
from qvideo.lookup.asking import Asker, NoAnswer
from qvideo.lookup.matching import Wanted
from qvideo.vault import MARK, Vault

FOLDER = "pictures"
KINDS = ((b"\xff\xd8", "jpg"), (b"\x89PNG", "png"), (b"RIFF", "webp"))


def wanted(there: str | None, mine: dict[str, Any], which: str | None, again: bool) -> bool:
    """Whether a picture is to be fetched. `there`: that which is here; `mine`: what qvideo put here before, and
    `which` it was. The owner's own is not replaced; one the owner took away comes only when all is asked `again`.
    """
    if which is None:
        return False
    if there is None:
        return again or "picture" not in mine
    return bool(mine.get("picture") == there and mine.get("which") != which)


def fetch(ask: Asker, vault: Vault, one: Wanted, said: dict[str, Any], before: dict[str, Any], again: bool = False) -> None:  # fmt: skip
    """The picture of who was found. A source that did not answer goes to `left`."""
    picture = said.get("picture") or {}
    if wanted(one.picture, before.get("written") or {}, picture.get("file"), again):
        try:
            if content := ask.fetch("pictures", picture["address"]):
                picture["waits"] = _keep(vault, content)
        except NoAnswer as error:
            said["left"] = [*said.get("left", []), error.source]


def _keep(vault: Vault, content: bytes) -> str | None:
    """Write it down; the name of the file, or None when it is no picture that browsers show."""
    ending = next((ending for begin, ending in KINDS if content.startswith(begin)), None)
    if ending is None:
        return None
    name = f"{hashlib.sha256(content).hexdigest()[:MARK]}.{ending}"
    write_bytes(found.folder(vault) / FOLDER / name, content)
    return name
