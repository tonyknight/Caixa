"""The text and the picture for who was found, from the pages they have elsewhere."""

from __future__ import annotations

from typing import Any, Sequence

from qvideo.lookup import commons, wikidata, wikipedia
from qvideo.lookup.asking import Asker, NoAnswer


def languages(wanted: str) -> list[str]:
    return list(dict.fromkeys((wanted, "en")))


def fill(ask: Asker, said: dict[str, Any], language: str) -> None:
    """Add `wikidata`, `text` and `picture` to someone found. Which source did not answer is written under `left`, so that it is
    asked the next time."""
    said["language"] = language
    said.pop("left", None)
    if one := wikidata.number((said.get("musicbrainz") or {}).get("links", {})):
        said["wikidata"] = one
    if "wikidata" not in said:
        return
    left: list[str] = []
    it, shown = None, None
    try:
        it = wikidata.entity(ask, said["wikidata"], languages(language))
    except NoAnswer as error:
        left.append(error.source)
    if it is not None:
        try:
            shown = _text(ask, said, it, languages(language))
        except NoAnswer as error:
            left.append(error.source)
        try:
            _picture(ask, said, [*wikidata.pictures(it), shown, *wikidata.pictures(it, wikidata.LOGO)])  # fmt: skip
        except NoAnswer as error:
            left.append(error.source)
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


def _text(ask: Asker, said: dict[str, Any], it: dict[str, Any], languages: Sequence[str]) -> str | None:  # fmt: skip
    """In the first of the languages that has one; and the picture that the article shows."""
    for language, title in wikidata.articles(it, languages):
        if text := wikipedia.texts(ask, language, [title]).get(title):
            shown: str | None = text.pop("shows", None)
            said["text"] = text
            return shown
    return None
