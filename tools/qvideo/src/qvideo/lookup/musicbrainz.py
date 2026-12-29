"""MusicBrainz: who an artist is, and whose a song is."""

from __future__ import annotations

import re
from typing import Any, Sequence
from urllib.parse import quote

from qvideo.lookup.asking import Asker

SOURCE = "MusicBrainz"
PAGE = 100  # what it gives at once, at most
LONGEST = 4000  # letters of a question: an address may not be as long as one likes
THE = re.compile(r"^the\s+(?=\S)", re.IGNORECASE)  # which one writes and another leaves out
SPECIAL = re.compile(r'([+\-&|!(){}\[\]^"~*?:\\/])')  # what means something in a question


def artist(ask: Asker, number: str) -> dict[str, Any] | None:
    """What is known of an artist: facts, who played with whom, and pages elsewhere."""
    said = ask.json(SOURCE, f"artist/{number}", inc="url-rels artist-rels genres", fmt="json")
    return None if said is None else plain(said)


def search(ask: Asker, name: str) -> list[dict[str, Any]]:
    """Artists with such a name, or with one that is like it; the likeliest first."""
    asked = _words(name)
    said = ask.json(SOURCE, "artist", query=f"artist:{asked} OR alias:{asked}", limit=PAGE, fmt="json")  # fmt: skip
    return [plain(one) for one in (said or {}).get("artists", [])]


def albums(ask: Asker, number: str) -> list[dict[str, Any]]:
    """Some of what an artist released, by which their owner can tell them from another."""
    said = ask.json(SOURCE, "release-group", artist=number, limit=PAGE, fmt="json") or {}
    kept = [{"title": one["title"], "first": one.get("first-release-date"), "type": one.get("primary-type")} for one in said.get("release-groups", [])]  # fmt: skip
    return [{key: value for key, value in one.items() if value} for one in kept]


def songs(ask: Asker, who: Sequence[str], titles: Sequence[str]) -> list[dict[str, Any]]:
    """Recordings of songs with such titles by someone, or by several together: whose they are."""
    asked = f"artist:({' AND '.join(_words(THE.sub('', one)) for one in who)}) AND recording:({' OR '.join(map(_words, titles))}) AND status:official"  # fmt: skip
    if not who or not titles or len(quote(asked)) > LONGEST:
        return []
    said = ask.json(SOURCE, "recording", query=asked, limit=PAGE, fmt="json")
    return [plain_song(one) for one in (said or {}).get("recordings", [])]


def _words(text: str) -> str:
    """A text as a question has it: these words in this order, and no sign means anything."""
    escaped = SPECIAL.sub(r"\\\1", text)
    return f'"{escaped}"'


# --- What is kept of an answer ---------------------------------------------------------------------------


def plain(said: dict[str, Any]) -> dict[str, Any]:
    """An artist as they answer, without what is empty or means something to MusicBrainz only."""
    life = said.get("life-span") or {}
    kept = {
        "id": said["id"],
        "name": said["name"],
        "also": [one["name"] for one in said.get("aliases") or []],
        "type": said.get("type"),
        "about": said.get("disambiguation"),
        "area": (said.get("area") or {}).get("name"),
        "from": (said.get("begin-area") or said.get("begin_area") or {}).get("name"),
        "began": life.get("begin"),
        "ended": life.get("end"),
        "over": bool(life.get("ended")),
        "genres": _genres(said),
        "with": [_who(one) for one in said.get("relations") or [] if one.get("artist")],
        "links": _links(said),
    }
    return {key: value for key, value in kept.items() if value}


def plain_song(said: dict[str, Any]) -> dict[str, Any]:
    """A recording: who is credited, and all of them as one name (`as`)."""
    credit = said.get("artist-credit") or []
    return {
        "title": said["title"],
        "as": "".join(f"{one.get('name', '')}{one.get('joinphrase') or ''}" for one in credit),
        "who": [_credited(one) for one in credit if one.get("artist")],
    }


def _credited(said: dict[str, Any]) -> dict[str, Any]:
    it = said["artist"]
    also = [it["name"], *(one["name"] for one in it.get("aliases") or [])]
    return {"id": it["id"], "name": said.get("name") or it["name"], "also": also}


def _genres(said: dict[str, Any]) -> list[str]:
    """Those most agree on first."""
    genres = said.get("genres") or []
    return [one["name"] for one in sorted(genres, key=lambda one: -int(one.get("count") or 0))]


def _who(said: dict[str, Any]) -> dict[str, Any]:
    kept = {
        "type": said["type"],
        "turned": said.get("direction") == "backward",
        "id": said["artist"]["id"],
        "name": said["artist"]["name"],
        "as": said.get("attributes"),
        "began": said.get("begin"),
        "ended": said.get("end"),
        "over": said.get("ended"),
    }
    return {key: value for key, value in kept.items() if value}


def _links(said: dict[str, Any]) -> dict[str, list[str]]:
    """Pages elsewhere, by what they are: `wikidata`, `official homepage`."""
    links: dict[str, list[str]] = {}
    for one in said.get("relations") or []:
        address = (one.get("url") or {}).get("resource")
        if address and not one.get("ended"):
            links.setdefault(one["type"], []).append(address)
    return links
