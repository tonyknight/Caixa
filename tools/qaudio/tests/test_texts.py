"""Texts, pictures and shows: against made-up sources."""

from __future__ import annotations

from typing import Any, Iterator

import pytest
from made_up_sources import MadeUp, album, link, number

from qaudio import names
from qaudio.lookup import commons, texts, wikidata, wikipedia
from qaudio.lookup.asking import Asker
from qaudio.lookup.matching import Wanted

WIKIDATA = "https://www.wikidata.org/wiki/"


@pytest.fixture
def made() -> Iterator[MadeUp]:
    with MadeUp() as sources:
        yield sources


def ask(made: MadeUp) -> Asker:
    return Asker(made.sources, wait=0.01, timeout=0.3)


def found() -> dict[str, Any]:
    """As MusicBrainz's part leaves it."""
    return {
        "state": "found",
        "musicbrainz": {"id": number(1, 1), "name": "The Paper Lanterns", "links": {"wikidata": [f"{WIKIDATA}Q11"]}},
        "albums": {
            "one": {"title": "Night Ferry", "musicbrainz": {"id": number(3, 1), "links": {"wikidata": [f"{WIKIDATA}Q12"]}}},
            "two": {"title": "Low Tide", "musicbrainz": {"id": number(3, 2), "title": "Low Tide"}},
            "three": {"title": "Nowhere Else"},
        },
    }  # fmt: skip


@pytest.fixture
def known(made: MadeUp) -> MadeUp:
    made.entities |= {
        "Q11": {"labels": {"en": "The Paper Lanterns"}, "claims": {"P18": ["Lanterns 1975.jpg"]},
                "pages": {"enwiki": "The Paper Lanterns", "ptwiki": "Paper Lanterns", "dewiki": "Papierlaternen"}},
        "Q12": {"labels": {"en": "Night Ferry"}, "pages": {"enwiki": "Night Ferry (album)"}},
    }  # fmt: skip
    made.articles |= {
        (
            "en",
            "The Paper Lanterns",
        ): "The Paper Lanterns were a band from Porto.\n\nThey were three.",
        ("pt", "Paper Lanterns"): "Os Paper Lanterns foram uma banda.",
        ("en", "Night Ferry (album)"): "Night Ferry is their first album.",
    }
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
    one, two, three = said["albums"].values()
    assert one["text"]["text"].startswith("Night Ferry is") and "text" not in two and "text" not in three  # fmt: skip
    assert "left" not in said and len(known.asked) == 3  # one question to each source


def test_the_language_of_the_settings_else_english(known: MadeUp) -> None:
    said = found()
    texts.fill(ask(known), said, "pt")
    assert said["text"]["language"] == "pt" and said["albums"]["one"]["text"]["language"] == "en"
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


def test_many_at_once(made: MadeUp) -> None:
    made.articles |= {("en", f"Album {one}"): f"About {one}." for one in range(45)}
    said = wikipedia.texts(ask(made), "en", [f"Album {one}" for one in range(50)])
    assert len(said) == 45 and said["Album 44"]["text"] == "About 44." and len(made.asked) == 3
    made.entities |= {f"Q{one}": {"labels": {}} for one in range(60)}
    assert len(wikidata.entities(ask(made), [f"Q{one}" for one in range(80)], ["en"])) == 60


# --- Shows -----------------------------------------------------------------------------------------------


def show(name: str, years: tuple[int, int] | None = None, **more: Any) -> Wanted:
    return Wanted("show", name, names.key(name), frozenset({names.key(name)}), years=years, **more)


@pytest.fixture
def shows(made: MadeUp) -> MadeUp:
    made.entities |= {
        "Q1": {"labels": {"en": "radio series"}}, "Q2": {"labels": {"en": "ship"}}, "Q3": {"labels": {"en": "Coast Network"}},
        "Q4": {"labels": {"en": "Tomás Vale"}}, "Q5": {"labels": {"en": "radio station"}}, "Q6": {"labels": {"en": "drama"}},
        "Q21": {"labels": {"en": "Harbour Watch"}, "aliases": ["The Watch"], "descriptions": {"en": "American radio drama"},
                "claims": {"P31": ["Q1"], "P580": ["+1941"], "P582": ["+1950"], "P449": ["Q3"], "P371": ["Q4"], "P136": ["Q6"], "P154": ["Watch.png"],
                           "P856": ["https://watch.example"]},
                "pages": {"enwiki": "Harbour Watch"}},
        "Q22": {"labels": {"en": "The Harbour Watch"}, "claims": {"P31": ["Q1"], "P580": ["+1998"], "P582": ["+2003"]}},
        "Q23": {"labels": {"en": "Harbour Watch"}, "claims": {"P31": ["Q2"]}},
        "Q24": {"labels": {"en": "Harbour Watcher"}, "claims": {"P31": ["Q1"]}},
        "Q25": {"labels": {"en": "Harbour Watch"}, "claims": {"P31": ["Q5"]}},
        "Q26": {"labels": {"en": "Night Post"}, "claims": {"P31": ["Q1"]}},
    }  # fmt: skip
    return made


def test_a_show_is_told_by_its_name_its_kind_and_its_years(shows: MadeUp) -> None:
    said = wikidata.show(ask(shows), show("The Harbour Watch", (1942, 1943)), ["en"])
    assert (said["state"], said["by"], said["wikidata"]) == ("found", "name", "Q21")
    assert said["facts"] == {
        "began": 1941, "ended": 1950, "stations": ["Coast Network"], "hosts": ["Tomás Vale"], "genres": ["drama"],
        "website": "https://watch.example",
    }  # fmt: skip
    shows.articles["en", "Harbour Watch"] = "A radio series."
    shows.pictures["Watch.png"] = {"LicenseShortName": "Public domain"}
    texts.fill(ask(shows), said, "en")
    assert (
        said["text"]["text"] == "A radio series." and said["picture"]["licence"] == "Public domain"
    )
    assert "entity" not in said


def test_a_show_that_could_be_several_is_for_the_owner(shows: MadeUp) -> None:
    said = wikidata.show(
        ask(shows), show("The Harbour Watch"), ["en"]
    )  # its episodes have no dates
    assert said["state"] == "check" and [one["id"] for one in said["candidates"]] == ["Q21", "Q22"]
    assert said["candidates"][0] == {
        "id": "Q21", "name": "Harbour Watch", "about": "American radio drama", "began": 1941, "ended": 1950, "stations": ["Coast Network"],
    }  # fmt: skip
    assert wikidata.show(ask(shows), show("Harbour Watch", (1970, 1971)), ["en"])["state"] == "check"  # fmt: skip
    assert wikidata.show(ask(shows), show("Night Post"), ["en"])["wikidata"] == "Q26"
    assert wikidata.show(ask(shows), show("Night Posts"), ["en"]) == {"state": "nobody"}
    chosen = wikidata.show(ask(shows), show("Harbour Watch", (1970, 1971), entity="Q22"), ["en"])
    assert (chosen["by"], chosen["wikidata"]) == ("chosen", "Q22")
