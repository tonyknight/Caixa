"""The right artist, or none: against made-up sources."""

from __future__ import annotations

from typing import Any, Iterator

import pytest
from made_up_video_sources import Artist, MadeUp, album, link, number, sung

from qvideo import names
from qvideo.lookup import musicbrainz, who
from qvideo.lookup.asking import Asker
from qvideo.lookup.matching import Wanted, choice, page, right, same_name, song, together

LANTERNS, OTHERS, RUI, ANA = (number(1, one) for one in range(1, 5))


@pytest.fixture
def made() -> Iterator[MadeUp]:
    with MadeUp() as sources:
        yield sources


def ask(made: MadeUp, name: str, *titles: str, **more: Any) -> dict[str, Any]:
    keys = frozenset({names.key(name)})
    wanted = Wanted(name, names.key(name), keys, songs=choice(titles, 3), **more)
    return who.artist(Asker(made.sources, wait=0.01), wanted)


def test_a_song_tells_who_it_is(made: MadeUp) -> None:
    band = Artist(
        LANTERNS, "The Paper Lanterns",
        more={"type": "Group", "begin-area": {"name": "Porto"}, "life-span": {"begin": "1974", "end": None, "ended": False},
              "genres": [{"name": "folk", "count": 2}, {"name": "jazz", "count": 9}]},
        relations=[link("wikidata", "https://www.wikidata.org/wiki/Q11"),
                   {"type": "member of band", "direction": "backward", "artist": {"id": RUI, "name": "Rui Prado"}, "attributes": ["guitar"], "begin": "1974", "end": None, "ended": False}],
    )  # fmt: skip
    choir = Artist(OTHERS, "Paper Lanterns", more={"disambiguation": "a choir"})
    made.add(band, choir)
    made.songs += [sung("Night Ferry (Remastered 2011)", band), sung("Low Tide", choir)]
    said = ask(made, "Paper Lanterns", "Night Ferry (Live in Porto)", "Nowhere Else")
    assert (said["state"], said["by"]) == ("found", "songs")
    assert said["musicbrainz"] == {
        "id": LANTERNS, "name": "The Paper Lanterns", "type": "Group", "from": "Porto", "began": "1974", "genres": ["jazz", "folk"],
        "with": [{"type": "member of band", "turned": True, "id": RUI, "name": "Rui Prado", "as": ["guitar"], "began": "1974"}],
        "links": {"wikidata": ["https://www.wikidata.org/wiki/Q11"]},
    }  # fmt: skip
    assert len(made.asked) == 2  # whose the songs are, and who that is


def test_a_number_decides(made: MadeUp) -> None:
    one, other = Artist(LANTERNS, "Papirlygter"), Artist(OTHERS, "The Paper Lanterns")
    made.add(one, other)
    made.songs.append(sung("Night Ferry", other))
    said = ask(made, "The Paper Lanterns", "Night Ferry", number=LANTERNS)
    assert (said["by"], said["musicbrainz"]["name"]) == ("number", "Papirlygter")
    assert len(made.asked) == 1
    # one that became another there, one that is no more, and one that the owner chose
    made.moved[number(1, 7)] = LANTERNS
    assert ask(made, "The Paper Lanterns", number=number(1, 7))["musicbrainz"]["id"] == LANTERNS
    said = ask(made, "The Paper Lanterns", "Night Ferry", number=number(1, 8))
    assert (said["by"], said["musicbrainz"]["id"]) == ("songs", OTHERS)
    assert ask(made, "The Paper Lanterns", number=OTHERS, chosen=True)["by"] == "chosen"
    assert ask(made, "The Paper Lanterns", entity="Q7") == {"state": "found", "by": "chosen", "wikidata": "Q7"}  # fmt: skip


def test_of_two_who_share_a_name_only_the_right_one_or_none(made: MadeUp) -> None:
    one = Artist(RUI, "Rui Prado", [album(1, "Salt")], more={"disambiguation": "pianist", "area": {"name": "Portugal"}})  # fmt: skip
    other = Artist(OTHERS, "Rui Prado", [album(2, "Second", "1990", "Single"), album(3, "First", "2001")])  # fmt: skip
    made.add(one, other)
    made.songs += [sung("Rope", one), sung("Rope", other), sung("Beacon", other)]
    # no song of theirs is here; both have the one that is; and nothing is known by which to ask
    for titles in (["Nowhere"], ["Rope"], []):
        said = ask(made, "Rui Prado", *titles)
        assert said["state"] == "check" and "musicbrainz" not in said
        assert [some["id"] for some in said["candidates"]] == [RUI, OTHERS]
    assert said["candidates"][0] == {"id": RUI, "name": "Rui Prado", "about": "pianist", "area": "Portugal", "albums": ["Salt"]}  # fmt: skip
    assert said["candidates"][1]["albums"] == ["First", "Second"]
    # the one with more of them is it
    assert ask(made, "Rui Prado", "Rope", "Beacon")["musicbrainz"]["id"] == OTHERS
    # a name that is only like it is nobody
    assert ask(made, "Ruy Prado", "Rope")["state"] == "nobody"


def test_a_song_that_somebody_of_another_name_has_says_nothing(made: MadeUp) -> None:
    made.songs.append(sung("Salt", Artist(RUI, "Paper Lanterns Trio")))
    assert ask(made, "Paper Lanterns", "Salt") == {"state": "nobody", "songs": ["Salt"]}


@pytest.mark.parametrize("name", ["Rui Prado & Ana Reis", "Ana Reis and Rui Prado", "Rui Prado with Ana Reis"])  # fmt: skip
def test_several_together_are_not_one_of_them(made: MadeUp, name: str) -> None:
    made.songs.append(sung("Two Boats", Artist(RUI, "Rui Prado"), Artist(ANA, "Ana Reis")))
    assert ask(made, name, "Two Boats")["state"] == "together"


def test_an_artist_who_has_a_guest_there(made: MadeUp) -> None:
    band = Artist(LANTERNS, "The Paper Lanterns")
    made.add(band)
    made.songs.append(sung("Lighthouse", band, Artist(ANA, "Ana Reis")))
    said = ask(made, "The Paper Lanterns", "Lighthouse (feat. Ana Reis)")
    assert (said["state"], said["musicbrainz"]["id"]) == ("found", LANTERNS)


def test_an_other_name_is_a_name(made: MadeUp) -> None:
    band = Artist(LANTERNS, "Papirlygter", also=["Paper Lanterns"])
    made.add(band)
    made.songs.append(sung("Night Ferry", band))
    assert ask(made, "The Paper Lanterns", "Night Ferry")["state"] == "found"
    assert same_name({"paperlanterns"}, {"name": "Paper Lanterns, The"})


@pytest.mark.parametrize("name", ['Who? "What"', "AC/DC & (Co.) [x]", "A:B\\C", "!!!", "Łódź + 1"])
def test_signs_mean_nothing_in_a_question(made: MadeUp, name: str) -> None:
    ask(made, name, "Night: Ferry?")
    assert made.asked and all(one.given["query"].startswith("artist:") for one in made.asked)
    assert f'"{musicbrainz.SPECIAL.sub(r"\\\1", name)}"' in made.asked[-1].given["query"]


def test_the_song_in_a_title() -> None:
    assert song("Night Ferry (Official Video) [HD]") == "Night Ferry" == song("Night Ferry - Live Version")  # fmt: skip
    assert song("Lighthouse (feat. Rui Prado)") == "Lighthouse" and song("(Untitled)") == "(Untitled)"  # fmt: skip
    # those of a middling length find the song, and only that one
    assert choice(["Go", "Go (Live)", "A night on the ferry", "?", "x" * 90], 2) == ["A night on the ferry", "Go"]  # fmt: skip
    assert together("Ana Reis feat. Rui Prado") == ["Ana Reis", "Rui Prado"]


def test_which_of_several() -> None:
    assert right([set(), {"a"}]) == 1 and right([{"a"}, {"a", "b"}]) == 1
    assert right([{"a"}, {"b"}]) is None and right([set(), set()]) is None and right([]) is None
    assert right([{"a", "b"}, {"b", "c"}]) is None and right([{"a"}, {"a"}]) is None


def test_the_page_an_owner_gives() -> None:
    assert page(f"https://musicbrainz.org/artist/{LANTERNS.upper()}/releases") == (LANTERNS, None)
    assert page("https://www.wikidata.org/wiki/Q42") == (None, "Q42")
    assert page("../../People/Rui Prado.html") == page("https://example.org/artist/1") == (None, None)  # fmt: skip
