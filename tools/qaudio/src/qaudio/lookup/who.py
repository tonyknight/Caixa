"""Who an artist is, asked of MusicBrainz: by their number, by an album here, or by their songs."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable

from qaudio import names
from qaudio.lookup import musicbrainz
from qaudio.lookup.asking import Asker
from qaudio.lookup.matching import (
    Wanted,
    bare,
    has_any,
    right,
    same_act,
    same_name,
    song,
    theirs,
    together,
)

SOME = 6  # albums that are named with a candidate, so that the owner can tell
FEW = 2  # of one name: for no more than these, one question about all of them saves none
RECORDS = 3  # of someone's own, of which a cover is asked for until there is one
TYPES = ("Album", "EP", "Single")  # the records whose cover may stand for somebody, the best first
PLAIN = {"Live"}  # what such a record may be besides: never a compilation, nor a soundtrack


@dataclass
class _Told:
    """What somebody's songs say."""

    number: str | None = None  # who it is; None: they do not tell, or it is several people
    together: bool = False  # it is several, who are credited together
    records: list[dict[str, Any]] = field(default_factory=list)  # their own


def artist(ask: Asker, wanted: Wanted) -> dict[str, Any]:
    """What MusicBrainz says: `state` is `found`, `check` (the owner has to choose), `together` (it is several people) or
    `nobody`. `records`: those of their own whose cover can stand for them."""
    if wanted.entity:
        return {"state": "found", "by": "chosen", "wikidata": wanted.entity, "records": []}
    if wanted.number:
        said = musicbrainz.artist(ask, wanted.number)
        if said is not None:
            by = "chosen" if wanted.chosen else "number"
            return _found(wanted, by, said, musicbrainz.albums(ask, said["id"]))
    told = None if wanted.albums else _by_songs(ask, wanted)
    if told and (said := _told(ask, wanted, told)):
        return said
    alike = [one for one in musicbrainz.search(ask, wanted.name) if same_name(wanted.keys, one)]
    if len(alike) > FEW and (one := _by_titles(ask, wanted, alike)):
        albums = musicbrainz.albums(ask, one["id"])
        if has_any(wanted.albums, albums):
            return _found(wanted, "albums", musicbrainz.artist(ask, one["id"]) or one, albums)
    known = [musicbrainz.albums(ask, one["id"]) for one in alike]
    which = right([has_any(wanted.albums, albums) for albums in known])
    if which is not None:
        said = musicbrainz.artist(ask, alike[which]["id"])
        return _found(wanted, "albums", said or alike[which], known[which])
    if told is None and (said := _told(ask, wanted, _by_songs(ask, wanted))):
        return said
    if not alike:
        return {"state": "nobody", "songs": wanted.songs, "records": []}
    some = [_candidate(one, albums) for one, albums in zip(alike, known)]
    return {"state": "check", "candidates": some, "songs": wanted.songs, "records": []}


def _by_songs(ask: Asker, wanted: Wanted) -> _Told:
    """Whose songs these are, in one question: those of the same name who have a song here, and more of them than any other."""
    if not wanted.songs:
        return _Told()
    titles = {names.key(one) for one in wanted.songs}
    has: dict[tuple[str, ...], set[str]] = defaultdict(set)
    records: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
    for one in musicbrainz.songs(ask, together(wanted.name), wanted.songs):
        title, who = names.key(song(one["title"])), tuple(it["id"] for it in one["who"])
        if who and title in titles and same_act(wanted, one["who"], one["as"]):
            has[who].add(title)
            records[who] += [it for it in one["records"] if set(it["by"]) <= set(who)]
    all = list(has)
    which = right([has[who] for who in all])
    if which is None:
        return _Told()
    who = all[which]
    return _Told(who[0] if len(who) == 1 else None, len(who) > 1, _own(records[who]))


def _told(ask: Asker, wanted: Wanted, told: _Told) -> dict[str, Any] | None:
    """What the songs told; None: nothing, and it can be asked in another way."""
    if told.number:
        said = musicbrainz.artist(ask, told.number) or {"id": told.number, "name": wanted.name}
        return {**_found(wanted, "songs", said, []), "records": told.records}
    if told.together:
        return {"state": "together", "songs": wanted.songs, "records": told.records}
    if wanted.few:
        return {"state": "nobody", "by": "songs", "songs": wanted.songs, "records": []}
    return None


def _own(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The records whose cover can stand for someone, the best first: an album before a single, the earliest of several."""
    fine = [one for one in records if one.get("type") in TYPES and set(one.get("kinds") or ()) <= PLAIN]  # fmt: skip
    fine.sort(key=lambda one: (TYPES.index(one["type"]), bool(one.get("kinds")), one.get("date") or "9"))  # fmt: skip
    each = {one["id"]: {"id": one["id"], "title": one["title"]} for one in reversed(fine)}
    order = list(dict.fromkeys(one["id"] for one in fine))
    return [each[one] for one in order[:RECORDS]]


def _by_titles(ask: Asker, wanted: Wanted, alike: list[dict[str, Any]]) -> dict[str, Any] | None:  # fmt: skip
    """Which of several with one name it is, by the titles here, in one question. None: that does not tell, and the
    albums of each have to be looked at."""
    titles = sorted({title for one in wanted.albums for title in (one.title, bare(one.title))})
    found = musicbrainz.whose(ask, [one["id"] for one in alike], titles) if titles else None
    which = right([has_any(wanted.albums, found[one["id"]]) for one in alike]) if found else None
    return None if which is None else alike[which]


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
        "records": _own({**one, "date": one.get("first")} for one in known),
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
