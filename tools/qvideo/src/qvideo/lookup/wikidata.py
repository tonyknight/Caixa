"""Wikidata: which article and which picture belong to someone."""

from __future__ import annotations

import re
from typing import Any, Sequence

from qvideo.lookup.asking import Asker

SOURCE = "Wikidata"
SOME = 3  # pictures of someone that are asked for, as the first may have no licence
PICTURE, LOGO = "P18", "P154"


def entity(ask: Asker, one: str, languages: Sequence[str]) -> dict[str, Any] | None:
    """What is known of someone."""
    said = ask.json(
        SOURCE, action="wbgetentities", ids=one, props="claims|sitelinks", languages="|".join(languages),
        sitefilter="|".join(f"{language}wiki" for language in languages), format="json", formatversion=2,
    )  # fmt: skip
    it = next(
        iter(((said or {}).get("entities") or {}).values()), None
    )  # (it may be another by now)
    return None if it is None or "missing" in it else it


def number(links: dict[str, list[str]]) -> str | None:
    """Which one it is, from the pages MusicBrainz knows."""
    for address in links.get("wikidata", []):
        if found := re.search(r"/(Q\d+)$", address):
            return found[1]
    return None


def articles(it: dict[str, Any], languages: Sequence[str]) -> list[tuple[str, str]]:
    """Its articles at Wikipedia, by language and title, the wanted language first."""
    pages = it.get("sitelinks") or {}
    return [(one, pages[f"{one}wiki"]["title"]) for one in languages if f"{one}wiki" in pages]


def pictures(it: dict[str, Any], kind: str = PICTURE) -> list[str]:
    """The names of pictures, or logos, at Wikimedia Commons, the best first; what was found to be wrong is left out."""
    said = [one for one in (it.get("claims") or {}).get(kind, []) if one.get("rank") != "deprecated"]  # fmt: skip
    said.sort(key=lambda one: one.get("rank") != "preferred")
    names = [(one["mainsnak"].get("datavalue") or {}).get("value") for one in said]
    return [one for one in names if isinstance(one, str) and one][:SOME]
