"""Who an artist is, asked of MusicBrainz."""

from __future__ import annotations

from typing import Any

from qaudio.lookup import musicbrainz
from qaudio.lookup.asking import Asker
from qaudio.lookup.matching import Wanted, has_any, right, same_name, theirs

SOME = 6  # albums that are named with a candidate, so that the owner can tell


def artist(ask: Asker, wanted: Wanted) -> dict[str, Any]:
    """What MusicBrainz says: `state` is `found`, `check` (the owner has to choose) or `nobody`."""
    if wanted.entity:
        return {"state": "found", "by": "chosen", "wikidata": wanted.entity}
    if wanted.number:
        said = musicbrainz.artist(ask, wanted.number)
        if said is not None:
            by = "chosen" if wanted.chosen else "number"
            return _found(wanted, by, said, musicbrainz.albums(ask, said["id"]))
    alike = [one for one in musicbrainz.search(ask, wanted.name) if same_name(wanted.keys, one)]
    if not alike:
        return {"state": "nobody"}
    known = [musicbrainz.albums(ask, one["id"]) for one in alike] if wanted.albums else [[] for _ in alike]  # fmt: skip
    which = right([has_any(wanted.albums, albums) for albums in known])
    if which is None:
        return {"state": "check", "candidates": [_candidate(one, albums) for one, albums in zip(alike, known)]}  # fmt: skip
    said = musicbrainz.artist(ask, alike[which]["id"])
    return _found(wanted, "albums", said or alike[which], known[which])


def album(ask: Asker, wanted: Wanted) -> dict[str, Any]:
    """An album of many artists, by its number."""
    said = musicbrainz.album(ask, wanted.number or "")
    return {"state": "nobody"} if said is None else {"state": "found", "by": "number", "musicbrainz": said}  # fmt: skip


def _found(wanted: Wanted, by: str, said: dict[str, Any], known: list[dict[str, Any]]) -> dict[str, Any]:  # fmt: skip
    albums = theirs(wanted.albums, known)
    return {
        "state": "found",
        "by": by,
        "musicbrainz": said,
        # Those that were not found are written down too, so that they are not looked for again.
        "albums": {
            one.key: {"title": one.title, **({"musicbrainz": albums[one.key]} if one.key in albums else {})}
            for one in wanted.albums
        },
    }  # fmt: skip


def _candidate(said: dict[str, Any], albums: list[dict[str, Any]]) -> dict[str, Any]:
    first = sorted(albums, key=lambda one: (one.get("type") != "Album", one.get("first") or "9"))
    kept = {key: said.get(key) for key in ("id", "name", "type", "about", "area", "from", "began", "ended")}  # fmt: skip
    kept["albums"] = [one["title"] for one in first[:SOME]]
    return {key: value for key, value in kept.items() if value}
