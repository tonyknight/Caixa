"""What the sources said (`found/`), as the values that a template has places for."""

from __future__ import annotations

from typing import Any

from qaudio.about import escaped
from qaudio.lookup.matching import page_of

MOST = 8  # genres
KINDS = {"Group": "band", "Person": "person", "Orchestra": "orchestra", "Choir": "choir", "Character": "character"}  # fmt: skip
NOT_PLAYED = {
    "original",
    "additional",
    "guest",
    "founder",
    "eponymous",
    "minor",
}  # beside instruments


def artist(name: str, said: dict[str, Any]) -> dict[str, Any]:
    known = said.get("musicbrainz") or {}
    person = known.get("type") in ("Person", "Character")
    began, ended = known.get("began"), known.get("ended")
    where = dict.fromkeys(one for one in (known.get("from"), known.get("area")) if one)
    return {
        "name": name,
        "type": KINDS.get(known.get("type", "")),
        "from": ", ".join(where),
        "born": began if person else None,
        "died": ended if person else None,
        "founded": None if person else began,
        "ended": None if person else ended,
        "genres": known.get("genres", [])[:MOST],
        "members": _with(known, turned=True),
        "member_of": _with(known, turned=False),
        "website": next(iter(known.get("links", {}).get("official homepage", [])), None),
        "musicbrainz": page_of(known["id"]) if known else None,
        **_from_elsewhere(said),
    }


def album(name: str, owner: str | None, said: dict[str, Any], asked_at: str) -> dict[str, Any]:
    """`said`: the album's part of what was found of its artist, or what was found of the album itself."""
    known = said.get("musicbrainz") or {}
    kinds = [one.lower() for one in known.get("kinds", [])]
    kind = (known.get("type") or "").lower()
    return {
        "name": name,
        "artist": owner,
        "type": " ".join((*kinds, "EP" if kind == "ep" else kind)).strip(),
        "released": known.get("first"),
        "genres": known.get("genres", [])[:MOST],
        "musicbrainz": f"https://musicbrainz.org/release-group/{known['id']}" if known else None,
        "cover_from": (said.get("cover") or {}).get("link"),
        **_from_elsewhere({**said, "asked_at": asked_at}),
    }


def show(name: str, said: dict[str, Any]) -> dict[str, Any]:
    facts = dict(said.get("facts", {}))
    began, ended = facts.pop("began", None), facts.pop("ended", None)
    return {"name": name, "years": years(began, ended), **facts, **_from_elsewhere(said)}


def years(began: Any, ended: Any) -> str | None:
    """`1941–1950`, `1941–`, `–1950`, or one year."""
    first, last = str(began or "")[:4], str(ended or "")[:4]
    return (first if first == last else f"{first}–{last}") or None


def _with(known: dict[str, Any], turned: bool) -> list[str]:
    """Who plays in a band, or in which bands someone plays; with what, and when: `Rui Prado (guitar, 1974–1980)`."""
    found: dict[str, list[dict[str, Any]]] = {}
    for one in known.get("with", []):
        if one["type"] == "member of band" and bool(one.get("turned")) is turned:
            found.setdefault(one["name"], []).append(one)
    lines = []
    for name, times in found.items():
        played = dict.fromkeys(what for one in times for what in one.get("as", []) if what not in NOT_PLAYED)  # fmt: skip
        when = sorted(
            {said for one in times if (said := years(one.get("began"), one.get("ended")))}
        )
        about = [*played, *when]
        lines.append(f"{name} ({', '.join(about)})" if about else name)
    return lines


def _from_elsewhere(said: dict[str, Any]) -> dict[str, Any]:
    text, picture = said.get("text") or {}, said.get("picture") or {}
    return {
        "wikidata": page_of(said["wikidata"]) if said.get("wikidata") else None,
        "text": escaped(text.get("text", "")),
        "text_from": text.get("link"),
        "text_licence": text.get("licence"),
        "picture_by": picture.get("by"),
        "picture_from": picture.get("link"),
        "picture_licence": picture.get("licence"),
        "looked_up": said.get("asked_at", "")[:10],
    }
