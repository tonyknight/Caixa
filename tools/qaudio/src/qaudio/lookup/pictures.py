"""Fetching the pictures of artists and shows, and covers for the albums that have none. They wait in
`.qaudio/found/pictures/` until they are put in their place (`describe.py`). There, too, is the cover of an album that stands
for an artist who has neither a photo nor an album with a cover here."""

from __future__ import annotations

import hashlib
from typing import Any, Sequence

from qaudio.files import write_bytes
from qaudio.lookup import found
from qaudio.lookup.asking import Asker, NoAnswer
from qaudio.lookup.matching import Wanted
from qaudio.vault import Vault

FOLDER = "pictures"
COVERS, SIZES = "Cover Art Archive", ("1200", "500")  # the older ones have only the smaller
KINDS = ((b"\xff\xd8", "jpg"), (b"\x89PNG", "png"), (b"RIFF", "webp"))
MARK = 16  # the start of a fingerprint, as in `covers.mark`


def wanted(there: str | None, mine: dict[str, Any], which: str | None, again: bool) -> bool:
    """Whether a picture is to be fetched. `there`: that which is here; `mine`: what qaudio put here before, and
    `which` it was. The owner's own is not replaced; one the owner took away comes only when all is asked `again`.
    """
    if which is None:
        return False
    if there is None:
        return again or "picture" not in mine
    return bool(mine.get("picture") == there and mine.get("which") != which)


def has_any(one: Wanted, said: dict[str, Any] = {}) -> bool:
    """Whether there is something to show for someone: a picture, or the cover of an album of theirs; here, or in what was
    just fetched."""
    fetched = [said.get("picture"), *(it.get("cover") for it in said.get("albums", {}).values())]
    here = one.picture or any(album.cover for album in one.albums)
    return bool(here or any(it and "waits" in it for it in fetched))


def fetch(ask: Asker, vault: Vault, one: Wanted, said: dict[str, Any], before: dict[str, Any], again: bool = False) -> None:  # fmt: skip
    """The picture of who was found, and the covers of their albums. Which sources did not answer goes to `left`."""
    left = said.pop("left", [])
    try:
        picture = said.get("picture") or {}
        if wanted(one.picture, before.get("written") or {}, picture.get("file"), again):
            if content := ask.fetch("pictures", picture["address"]):
                picture["waits"] = _keep(vault, content)
    except NoAnswer as error:
        left.append(error.source)
    covers = said.get("albums", {})
    albums = [(album.cover, covers.get(album.key, {}), before.get("albums", {}).get(album.key, {})) for album in one.albums]  # fmt: skip
    if one.kind == "album":
        albums = [(one.picture, said, before)]
    try:
        for there, it, was in albums:
            number = (it.get("musicbrainz") or {}).get("id")
            cover = was.get("cover") or {}
            if wanted(there, was.get("written") or {}, number, again):
                it["cover"] = _cover(ask, vault, number, {} if again else cover)
            elif number and cover.get("which") == number:
                it["cover"] = cover
        if said.get("records") and not left and not has_any(one, said):
            _stand_in(ask, vault, said)
    except NoAnswer as error:
        left.append(error.source)
    if left:
        said["left"] = left


def _stand_in(ask: Asker, vault: Vault, said: dict[str, Any]) -> None:
    """The cover of the first of someone's records that has one goes to `record`; an empty one: none has. It is asked once."""
    if "record" in said:
        return
    for one in said["records"]:
        cover = _cover(ask, vault, one["id"], {}, SIZES[-1:])
        if "waits" in cover:
            said["record"] = {"title": one["title"], "which": one["id"], "file": cover["waits"], "link": cover["link"]}  # fmt: skip
            return
    said["record"] = {}


def _cover(
    ask: Asker, vault: Vault, number: str | None, before: dict[str, Any], sizes: Sequence[str] = SIZES
) -> dict[str, Any]:  # fmt: skip
    if before.get("which") == number and "waits" not in before:
        return before  # it was asked for: there is none
    for size in sizes:
        address = f"{ask.sources[COVERS].address}release-group/{number}/front-{size}"
        if (content := ask.fetch(COVERS, address)) and (file := _keep(vault, content)):
            return {"which": number, "waits": file, "link": f"https://musicbrainz.org/release-group/{number}/cover-art"}  # fmt: skip
    return {"which": number}


def _keep(vault: Vault, content: bytes) -> str | None:
    """Write it down; the name of the file, or None when it is no picture that browsers show."""
    ending = next((ending for begin, ending in KINDS if content.startswith(begin)), None)
    if ending is None:
        return None
    name = f"{hashlib.sha256(content).hexdigest()[:MARK]}.{ending}"
    write_bytes(found.folder(vault) / FOLDER / name, content)
    return name
