"""What another program found out about artists already, so that the sources are not asked about them again."""

from __future__ import annotations

from typing import Any, Iterable, Iterator

from qvideo.lookup import found, pictures
from qvideo.lookup.matching import Wanted
from qvideo.lookup.wanted import wanted
from qvideo.vault import Vault

KEPT = ("state", "by", "musicbrainz", "wikidata", "language", "text", "picture")


def new(vault: Vault, some: Iterable[Any]) -> list[tuple[Wanted, Any]]:
    """Of these, those who are here, of whom nothing is known yet, and who are nobody else."""
    here = {one.key: one for one in wanted(vault)}
    return list(_new(vault, here, some))


def _new(
    vault: Vault, here: dict[str, Wanted], some: Iterable[Any]
) -> Iterator[tuple[Wanted, Any]]:
    for one in some:
        artist, said = here.get(one.key), one.said
        if artist is None or said.get("version") != found.VERSION or said.get("state") != "found":
            continue
        if artist.number not in (
            None,
            (said.get("musicbrainz") or {}).get("id"),
        ) or artist.entity not in (None, said.get("wikidata")):
            continue
        if found.read(found.path(vault, one.key)) is None:
            del here[one.key]  # (the first who knows of them is heard)
            yield artist, one


def take(vault: Vault, some: Iterable[Any]) -> int:
    many = 0
    for artist, one in new(vault, some):
        said = {name: one.said[name] for name in KEPT if name in one.said}
        if picture := said.get("picture"):
            said["picture"] = {name: value for name, value in picture.items() if name != "waits"}
            waits = _picture(vault, one) if artist.picture is None else None
            if waits:
                said["picture"]["waits"] = waits
            elif artist.picture is None:
                said["left"] = ["pictures"]  # (it is fetched the next time)
        found.write(vault, artist, {"asked_at": one.said["asked_at"], **said}, {})
        many += 1
    return many


def _picture(vault: Vault, one: Any) -> str | None:
    try:
        return pictures.keep(vault, one.picture.read_bytes()) if one.picture else None
    except OSError:
        return None
