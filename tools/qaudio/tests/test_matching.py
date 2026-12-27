"""The right one, or none: against made-up sources."""

from __future__ import annotations

from typing import Any, Iterator

import pytest
from made_up_sources import Artist, MadeUp, album, link, number

from qaudio import names
from qaudio.lookup import musicbrainz, who
from qaudio.lookup.asking import Asker
from qaudio.lookup.matching import Here, Wanted, bare, page, right, same_name, theirs

LANTERNS, OTHERS, RUI = number(1, 1), number(1, 2), number(1, 3)


@pytest.fixture
def made() -> Iterator[MadeUp]:
    with MadeUp() as sources:
        yield sources


def wanted(name: str, *titles: str | Here, **more: Any) -> Wanted:
    albums = [Here(f"{names.key(one)}|x", one) if isinstance(one, str) else one for one in titles]
    return Wanted("artist", name, names.key(name), frozenset({names.key(name)}), albums=albums, **more)  # fmt: skip


def ask(made: MadeUp, one: Wanted) -> dict[str, Any]:
    return who.artist(Asker(made.sources, wait=0.01), one)


def test_an_album_here_tells_who_it_is(made: MadeUp) -> None:
    made.add(
        Artist(OTHERS, "Paper Lanterns", [album(1, "Low Tide", "1999")], more={"disambiguation": "a choir"}),
        Artist(
            LANTERNS, "The Paper Lanterns", [album(2, "Night Ferry", "1976-03-01", page="Q12"), album(3, "Harbour Lights", "1978")],
            more={"type": "Group", "begin-area": {"name": "Porto"}, "life-span": {"begin": "1974", "end": None, "ended": False},
                  "genres": [{"name": "folk", "count": 2}, {"name": "jazz", "count": 9}]},
            relations=[link("wikidata", "https://www.wikidata.org/wiki/Q11"),
                       {"type": "member of band", "direction": "backward", "artist": {"id": RUI, "name": "Rui Prado"}, "attributes": ["guitar"], "begin": "1974", "end": None, "ended": False}],
        ),
        Artist(number(1, 9), "The Paper Lantern Orchestra", [album(4, "Night Ferry")]),
    )  # fmt: skip
    said = ask(made, wanted("Paper Lanterns", "Night Ferry (2011 Remaster)", "Nowhere Else"))
    assert said["state"] == "found" and said["by"] == "albums"
    assert said["musicbrainz"] == {
        "id": LANTERNS, "name": "The Paper Lanterns", "type": "Group", "from": "Porto", "began": "1974", "genres": ["jazz", "folk"],
        "with": [{"type": "member of band", "turned": True, "id": RUI, "name": "Rui Prado", "as": ["guitar"], "began": "1974"}],
        "links": {"wikidata": ["https://www.wikidata.org/wiki/Q11"]},
    }  # fmt: skip
    ferry, nowhere = said["albums"].values()
    assert ferry["musicbrainz"]["first"] == "1976-03-01" and ferry["musicbrainz"]["links"]["wikidata"] == ["https://www.wikidata.org/wiki/Q12"]  # fmt: skip
    assert nowhere == {"title": "Nowhere Else"}
    assert len(made.asked) == 4  # the name, the albums of each of the two, and the artist


def test_a_number_in_the_tags_decides(made: MadeUp) -> None:
    made.add(Artist(LANTERNS, "Papirlygter", [album(1, "Night Ferry")]), Artist(OTHERS, "The Paper Lanterns", [album(2, "Night Ferry")]))  # fmt: skip
    said = ask(made, wanted("The Paper Lanterns", "Night Ferry", number=LANTERNS))
    assert (said["by"], said["musicbrainz"]["name"]) == ("number", "Papirlygter") and len(made.asked) == 2  # fmt: skip
    # one that became another there, and one that is no more
    made.moved[number(1, 7)] = LANTERNS
    said = ask(made, wanted("The Paper Lanterns", number=number(1, 7)))
    assert said["musicbrainz"]["id"] == LANTERNS
    said = ask(made, wanted("The Paper Lanterns", "Night Ferry", number=number(1, 8)))
    assert (said["by"], said["musicbrainz"]["id"]) == ("albums", OTHERS)


def test_nobody_is_guessed(made: MadeUp) -> None:
    made.add(
        Artist(RUI, "Rui Prado", [album(1, "Salt")], more={"disambiguation": "pianist", "area": {"name": "Portugal"}}),
        Artist(OTHERS, "Rui Prado", [album(2, "Greatest Hits", "1990"), album(3, "Salt", "2001", "Single")]),
    )  # fmt: skip
    # none of his albums is here; both have the one that is; and somebody of whom no album is here
    for one in (wanted("Rui Prado", "Rope"), wanted("Rui Prado", "Salt"), wanted("Rui Prado")):
        said = ask(made, one)
        assert said["state"] == "check" and "musicbrainz" not in said
        assert [some["id"] for some in said["candidates"]] == [RUI, OTHERS]
    assert ask(made, wanted("Rui Prado", "Rope"))["candidates"][0] == {
        "id": RUI, "name": "Rui Prado", "about": "pianist", "area": "Portugal", "albums": ["Salt"],
    }  # fmt: skip
    # the one with more of them is it
    assert ask(made, wanted("Rui Prado", "Salt", "Greatest Hits"))["musicbrainz"]["id"] == OTHERS
    # a name that is only like it is nobody
    said = ask(made, wanted("Ruy Prado", "Salt"))
    assert said["state"] == "nobody" and not said["records"]


def namesakes(made: MadeUp, many: int) -> list[str]:
    """Several with one name; all have a `Greatest Hits`, and each an album that is only theirs."""
    ids = [number(2, one) for one in range(many)]
    made.add(*(
        Artist(one, "Ana Reis", [album(2 * at, f"Beacon {at}", "1980"), album(2 * at + 1, "Greatest Hits")])
        for at, one in enumerate(ids)
    ))  # fmt: skip
    return ids


def questions(made: MadeUp) -> list[str]:
    return [one.path.removeprefix("ws/2/").partition("/")[0] for one in made.of("MusicBrainz")]


def test_however_many_have_a_name_one_question_tells_who_it_is(made: MadeUp) -> None:
    ids = namesakes(made, 30)
    said = ask(
        made, wanted("Ana Reis", "Greatest Hits", "Beacon 17 (Deluxe Edition)", "Not theirs")
    )
    assert (said["state"], said["by"], said["musicbrainz"]["id"]) == ("found", "albums", ids[17])
    assert [one["title"] for one in said["albums"].values() if "musicbrainz" in one] == [
        "Greatest Hits",
        "Beacon 17 (Deluxe Edition)",
    ]
    # the name; whose these albums are; what the one who is meant released; and who that is
    assert questions(made) == ["artist", "release-group", "release-group", "artist"]


def test_what_one_question_does_not_tell_is_looked_at_one_by_one(made: MadeUp) -> None:
    ids = namesakes(made, 3)
    # all three have it, and nobody has it: the owner is shown the albums of each
    for title in ("Greatest Hits", "Rope"):
        made.asked.clear()
        said = ask(made, wanted("Ana Reis", title))
        assert [one["id"] for one in said["candidates"]] == ids
        assert [one["albums"] for one in said["candidates"]] == [[f"Beacon {one}", "Greatest Hits"] for one in range(3)]  # fmt: skip
        assert questions(made) == ["artist"] + 4 * ["release-group"]
    # a title that a search does not find, as it is written in other words
    said = ask(made, wanted("Ana Reis", "Beacon1"))
    assert said["musicbrainz"]["id"] == ids[1]


def test_a_question_that_would_be_too_long_is_not_asked(made: MadeUp) -> None:
    ids = namesakes(made, 3)
    many = [f"A title that is rather long, as some are, and has a number: {one}" for one in range(80)]  # fmt: skip
    assert ask(made, wanted("Ana Reis", *many, "Beacon 2"))["musicbrainz"]["id"] == ids[2]
    assert all("arid" not in one.given.get("query", "") for one in made.asked)


def test_an_other_name_is_a_name(made: MadeUp) -> None:
    made.add(Artist(LANTERNS, "Papirlygter", [album(1, "Night Ferry")], also=["Paper Lanterns"]))
    assert ask(made, wanted("The Paper Lanterns", "Night Ferry"))["state"] == "found"


@pytest.mark.parametrize("name", ['Who? "What"', "AC/DC & (Co.) [x]", "A:B\\C", "!!!", "Łódź + 1"])
def test_signs_mean_nothing_in_a_question(made: MadeUp, name: str) -> None:
    made.add(Artist(LANTERNS, name, [album(1, "Night Ferry")]))
    ask(made, wanted(name, "Night Ferry"))
    assert made.asked[0].given["query"].startswith("artist:") and len(made.asked) >= 1
    said = musicbrainz.SPECIAL.sub(r"\\\1", name)
    assert f'"{said}"' in made.asked[0].given["query"]


def test_all_albums_are_seen_not_only_the_first_hundred(made: MadeUp) -> None:
    made.add(Artist(LANTERNS, "The Paper Lanterns", [album(one, f"Song {one}") for one in range(250)]))  # fmt: skip
    assert ask(made, wanted("The Paper Lanterns", "Song 249"))["state"] == "found"
    assert [one.given.get("offset") for one in made.asked if one.path.endswith("release-group")] == ["0", "100", "200"]  # fmt: skip


def test_several_albums_with_one_title() -> None:
    known = [
        {"id": "a", "title": "Paper Lanterns", "first": "1976", "type": "Album"},
        {"id": "b", "title": "Paper Lanterns", "first": "1990-02", "type": "Album"},
        {"id": "c", "title": "Low Tide", "first": "1980", "type": "Album"},
        {"id": "d", "title": "Low Tide", "first": "1980", "type": "Single"},
        {"id": "e", "title": "Low Tide", "first": "1985", "type": "Album", "kinds": ["Live"]},
    ]

    def which(title: str, year: int | None = None, number: str | None = None) -> str | None:
        found = theirs([Here("one", title, year, number)], known)
        return found["one"]["id"] if found else None

    assert which("Paper Lanterns", 1990) == "b" and which("The Paper Lanterns", 1976) == "a"
    assert (
        which("Paper Lanterns") is None and which("Paper Lanterns", 2011) is None
    )  # nobody can say
    assert which("Paper Lanterns", 2011, "a") == "a"
    assert which("Low Tide", 1980) == which("Low Tide", 2011) == "c" and which("Low Tide", 1985) == "e"  # fmt: skip
    assert which("Low Tide - Single", 1980) == "d"


def test_what_is_only_an_edition() -> None:
    assert bare("Night Ferry (Deluxe Edition) [Remastered]") == "Night Ferry"
    assert bare("Night Ferry - EP") == "Night Ferry" and bare("Salt (With Strings)") == "Salt (With Strings)"  # fmt: skip
    assert bare("(Special Edition)") == "(Special Edition)"


def test_which_of_several() -> None:
    assert right([set(), {"a"}]) == 1 and right([{"a"}, {"a", "b"}]) == 1
    assert right([{"a"}, {"b"}]) is None and right([set(), set()]) is None and right([]) is None
    assert right([{"a", "b"}, {"b", "c"}]) is None and right([{"a"}, {"a"}]) is None


def test_the_page_an_owner_gives() -> None:
    assert page(f"https://musicbrainz.org/artist/{LANTERNS.upper()}/releases") == (LANTERNS, None)
    assert page("https://www.wikidata.org/wiki/Q42") == (None, "Q42")
    assert page("../../People/Rui Prado.html") == page("https://example.org/artist/1") == (None, None)  # fmt: skip
    assert same_name({"paperlanterns"}, {"name": "Paper Lanterns, The"})
