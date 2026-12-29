"""Who an artist is, asked of MusicBrainz: by their number, or by their songs."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from qvideo import names
from qvideo.lookup import musicbrainz
from qvideo.lookup.asking import Asker
from qvideo.lookup.matching import Wanted, right, same_name, song, together, whose

SOME = 6  # albums that are named with a candidate, so that the owner can tell
CLOSELY = 5  # candidates whose albums are asked for: each is a question


def artist(ask: Asker, wanted: Wanted) -> dict[str, Any]:
    """What MusicBrainz says: `state` is `found`, `check` (the owner has to choose), `together` (it is several people) or
    `nobody`."""
    if wanted.entity:
        return {"state": "found", "by": "chosen", "wikidata": wanted.entity}
    if wanted.number and (said := musicbrainz.artist(ask, wanted.number)) is not None:
        return {
            "state": "found",
            "by": "chosen" if wanted.chosen else "number",
            "musicbrainz": said,
        }
    who, songs = _by_songs(ask, wanted), {"songs": wanted.songs}
    if len(who) > 1:
        return {"state": "together", **songs}
    if who:
        known = musicbrainz.artist(ask, who[0]) or {"id": who[0], "name": wanted.name}
        return {"state": "found", "by": "songs", "musicbrainz": known, **songs}
    alike = [one for one in musicbrainz.search(ask, wanted.name) if same_name(wanted.keys, one)]
    if not alike:
        return {"state": "nobody", **songs}
    some = [_candidate(one, musicbrainz.albums(ask, one["id"]) if at < CLOSELY else []) for at, one in enumerate(alike)]  # fmt: skip
    return {"state": "check", "candidates": some, **songs}


def _by_songs(ask: Asker, wanted: Wanted) -> tuple[str, ...]:
    """Whose songs these are, in one question: those of the same name who have a song here, and more of them than any other;
    several, who are credited together; or nobody."""
    titles = {names.key(one) for one in wanted.songs}
    has: dict[tuple[str, ...], set[str]] = defaultdict(set)
    if titles:
        for one in musicbrainz.songs(ask, together(wanted.name), wanted.songs):
            title = names.key(song(one["title"]))
            if title in titles and (who := whose(wanted, one["who"], one["as"])):
                has[who].add(title)
    all = list(has)
    which = right([has[who] for who in all])
    return () if which is None else all[which]


def _candidate(said: dict[str, Any], albums: list[dict[str, Any]]) -> dict[str, Any]:
    first = sorted(albums, key=lambda one: (one.get("type") != "Album", one.get("first") or "9"))
    kept = {key: said.get(key) for key in ("id", "name", "type", "about", "area", "from", "began", "ended")}  # fmt: skip
    kept["albums"] = [one["title"] for one in first[:SOME]]
    return {key: value for key, value in kept.items() if value}
