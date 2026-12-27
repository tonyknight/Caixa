"""The text and the picture for what was found, from the pages it has elsewhere."""

from __future__ import annotations

from typing import Any, Sequence

from qaudio.lookup import commons, wikidata, wikipedia
from qaudio.lookup.asking import Asker, NoAnswer

WAYS = 2  # to a picture that are tried; whoever has none, and was asked about when there were fewer, is asked about again


def languages(wanted: str) -> list[str]:
    return list(dict.fromkeys((wanted, "en")))


def fill(ask: Asker, said: dict[str, Any], language: str) -> None:
    """Add `wikidata`, `text` and `picture` to someone found, and `text` to their albums. Which sources did
    not answer is written under `left`, so that they are asked the next time."""
    said["language"] = language
    said.pop("left", None)
    known: dict[str, dict[str, Any]] = {}
    if "entity" in said:
        known[said["wikidata"]] = said.pop("entity")
    all = [said, *said.get("albums", {}).values()]
    for one in all:
        if entity := wikidata.entity((one.get("musicbrainz") or {}).get("links", {})):
            one["wikidata"] = entity
    left = []
    try:
        missing = {one["wikidata"] for one in all if "wikidata" in one} - set(known)
        known |= wikidata.entities(ask, missing, languages(language))
    except NoAnswer as error:
        left.append(error.source)
    of = [(one, known[one["wikidata"]]) for one in all if one.get("wikidata") in known]
    shown: list[str | None] = []
    try:
        _texts(ask, of, languages(language))
        shown = [one.get("text", {}).pop("shows", None) for one, _entity in of]
    except NoAnswer as error:
        left.append(error.source)
    try:
        for one, it in of[:1]:
            if one is said:
                _picture(ask, said, [*wikidata.pictures(it), *shown[:1], *wikidata.pictures(it, wikidata.LOGO)])  # fmt: skip
    except NoAnswer as error:
        left.append(error.source)
    said["ways"] = WAYS
    if left:
        said["left"] = left


def _picture(ask: Asker, said: dict[str, Any], files: Sequence[str | None]) -> None:
    """The first of these that may be shown."""
    wanted = [file for file in files if file]
    found = commons.pictures(ask, wanted) if wanted else {}
    for file in wanted:
        if file in found:
            said["picture"] = {"file": file, **found[file]}
            return


def _texts(ask: Asker, of: Sequence[tuple[dict[str, Any], dict[str, Any]]], languages: Sequence[str]) -> None:  # fmt: skip
    """In the first of the languages that has one."""
    waiting = [(one, dict(wikidata.articles(entity, languages))) for one, entity in of]
    for language in languages:
        some = [(one, titles[language]) for one, titles in waiting if language in titles]
        found = wikipedia.texts(ask, language, [title for _, title in some]) if some else {}
        for one, title in some:
            if title in found:
                one["text"] = dict(found[title])
        waiting = [(one, titles) for one, titles in waiting if titles.get(language) not in found]
