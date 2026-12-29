"""Texts and pictures: against made-up sources."""

from __future__ import annotations

from typing import Any, Iterator

import pytest
from made_up_video_sources import MadeUp, number

from qvideo.lookup import commons, texts
from qvideo.lookup.asking import Asker


@pytest.fixture
def made() -> Iterator[MadeUp]:
    with MadeUp() as sources:
        yield sources


def ask(made: MadeUp) -> Asker:
    return Asker(made.sources, wait=0.01, timeout=0.3)


def found() -> dict[str, Any]:
    """As MusicBrainz's part leaves it."""
    links = {"wikidata": ["https://www.wikidata.org/wiki/Q11"]}
    return {
        "state": "found",
        "musicbrainz": {"id": number(1, 1), "name": "The Paper Lanterns", "links": links},
    }


@pytest.fixture
def known(made: MadeUp) -> MadeUp:
    made.entities["Q11"] = {
        "labels": {"en": "The Paper Lanterns"}, "claims": {"P18": ["Lanterns 1975.jpg"]},
        "pages": {"enwiki": "The Paper Lanterns", "ptwiki": "Paper Lanterns", "dewiki": "Papierlaternen"},
    }  # fmt: skip
    made.articles |= {
        ("en", "The Paper Lanterns"): "The Paper Lanterns were a band from Porto.\n\nThey were three.",
        ("pt", "Paper Lanterns"): "Os Paper Lanterns foram uma banda.",
    }  # fmt: skip
    made.pictures["Lanterns 1975.jpg"] = {
        "Artist": '<a href="//commons.wikimedia.org/wiki/User:Inês">Inês&nbsp;Lobo</a><style>p {}</style>', "LicenseShortName": "CC BY-SA 3.0",
        "LicenseUrl": "https://creativecommons.org/licenses/by-sa/3.0",
    }  # fmt: skip
    return made


def test_a_text_and_a_picture_with_where_they_are_from(known: MadeUp) -> None:
    said = found()
    texts.fill(ask(known), said, "en")
    assert said["text"] == {
        "title": "The Paper Lanterns", "language": "en", "link": "https://en.wikipedia.org/wiki/The_Paper_Lanterns", "revision": 4711,
        "text": "The Paper Lanterns were a band from Porto.\n\nThey were three.", "licence": "CC BY-SA 4.0",
        "licence_link": "https://creativecommons.org/licenses/by-sa/4.0/",
    }  # fmt: skip
    assert said["picture"] == {
        "file": "Lanterns 1975.jpg", "address": f"{known.base}/pictures/Lanterns_1975.jpg", "by": "Inês Lobo", "licence": "CC BY-SA 3.0",
        "licence_link": "https://creativecommons.org/licenses/by-sa/3.0", "link": "https://commons.wikimedia.org/wiki/File:Lanterns_1975.jpg",
    }  # fmt: skip
    assert "left" not in said and len(known.asked) == 3  # one question to each source


def test_the_language_of_the_settings_else_english(known: MadeUp) -> None:
    said = found()
    texts.fill(ask(known), said, "pt")
    assert said["text"]["language"] == "pt"
    said = found()
    texts.fill(ask(known), said, "de")  # there is an article, but nothing in it
    assert said["text"]["language"] == "en"


@pytest.mark.parametrize("gone", ["Wikidata", "Wikipedia", "Wikimedia Commons"])
def test_a_source_that_is_gone_is_asked_the_next_time(known: MadeUp, gone: str) -> None:
    known.trouble[gone] = 503
    said = found()
    texts.fill(ask(known), said, "en")
    assert said["left"] == [gone] and said["musicbrainz"]["name"] == "The Paper Lanterns"
    assert ("text" in said, "picture" in said) == (gone == "Wikimedia Commons", gone == "Wikipedia")
    known.trouble.clear()
    texts.fill(ask(known), said, "en")
    assert "left" not in said and "text" in said and "picture" in said


def test_a_picture_without_a_licence_is_not_shown(known: MadeUp) -> None:
    known.pictures["Lanterns 1975.jpg"] = {"Artist": "Somebody"}
    assert commons.pictures(ask(known), ["Lanterns 1975.jpg", "Nothing.jpg"]) == {}


def test_without_a_picture_at_wikidata_the_one_of_the_article_is_taken(known: MadeUp) -> None:
    said = known.pictures["Lanterns 1975.jpg"]
    known.shown["en", "The Paper Lanterns"] = "On the quay.jpg"
    known.pictures["On the quay.jpg"] = {**said, "Artist": "Rui Prado"}
    known.pictures["Logo.png"] = said

    def file(**claims: Any) -> Any:
        known.entities["Q11"]["claims"] = claims
        known.asked.clear()
        some = found()
        texts.fill(ask(known), some, "en")
        assert len(known.asked) == 2 + bool(claims or known.shown)  # one question to each source
        return some.get("picture", {}).get("file")

    assert file(P18=["Lanterns 1975.jpg"], P154=["Logo.png"]) == "Lanterns 1975.jpg"
    assert file(P154=["Logo.png"]) == "On the quay.jpg"  # rather than a logo
    assert file() == "On the quay.jpg"
    del known.pictures["On the quay.jpg"]["LicenseShortName"]
    assert file() is None and file(P154=["Logo.png"]) == "Logo.png"
    known.shown.clear()
    assert file() is None
