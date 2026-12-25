"""Every value is in its column, from every kind of tag, with its source and what disagreed."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import audio_family as made
import pytest

from qaudio import names, sound, tags
from qaudio.raw import Raw


def read(path: Path, shows: bool = False) -> tags.Tags:
    said = sound.look(path)
    assert said is not None, path
    return tags.read(path, said, shows)


@pytest.mark.parametrize(
    "folder, one", [("music", one) for one in made.MUSIC if one.gives] + [("radio", one) for one in made.RADIO],
    ids=lambda one: getattr(one, "path", one),
)  # fmt: skip
def test_what_each_file_gives(family: made.Family, folder: str, one: made.Made) -> None:
    said = read(family.root / folder / one.path, shows=folder == "radio")
    for what, wanted in one.gives.items():
        if what == "credits":
            assert {tuple(credit) for credit in said.credits} == wanted
        elif what == "conflicts":
            assert {(field, value) for (field, _tag), value in said.conflicts.items()} == wanted
        elif what in ("genres", "lyrics", "sort_names", "musicbrainz_ids"):
            assert getattr(said, what) == wanted, what
        else:
            assert said.values.get(what) == wanted, what
    if "conflicts" not in one.gives:
        assert said.conflicts == {}
    if folder == "music":  # nothing is made up
        assert set(said.values) - set(one.gives) <= {
            "cx_date_released",
            "cx_date_first_released",
            "cx_track_count",
        }


def test_the_source_of_each_value(family: made.Family) -> None:
    for name, wanted in {
        "1.mp3": {"cx_title": "TIT2", "cx_date_released": "TDRL", "cx_date_recorded": "TDRC", "performer": "TMCL",
                  "producer": "TIPL", "cx_stars": "POPM", "musicbrainz_release_id": "TXXX:MusicBrainz Album Id"},
        "2.mp3": {"cx_date_released": "TYER", "cx_date_first_released": "TXXX:ORIGINALDATE", "performer": "IPLS"},
        "3.m4a": {"cx_title": "©nam", "cx_description": "ldes", "producer": "----:PRODUCER"},
        "4.flac": {"cx_title": "TITLE", "cx_label": "LABEL", "performer": "PERFORMER"},
    }.items():  # fmt: skip
        said = read(family.music / "All There Is" / name)
        assert {field: said.sources[field] for field in wanted} == wanted, name
        assert {one.role for one in said.credits} <= set(said.sources), name
        assert set(said.values) - {"cx_date"} <= set(said.sources), name
    assert read(family.music / "Loose/old.mp3").sources["cx_title"] == "ID3v1"
    assert (
        read(family.radio / "Harbour Watch/1943-01-05 The Bell.mp3", True).sources["cx_title"]
        == "file name"
    )


def test_the_buyer_is_nowhere(family: made.Family) -> None:
    assert "uyer" not in repr(read(family.music / "Bought/01 Pilot.m4a"))


def of(shows: bool = False, stem: str = "a", **said: Any) -> tags.Tags:
    """As if a FLAC file had these tags."""
    raw = Raw("named")
    for name, value in said.items():
        raw.add(name, *(value if isinstance(value, list) else [value]))
    return tags.make(raw, stem, shows)


def who(said: tags.Tags) -> list[tuple[str, str]]:
    return [(one.role, one.name) for one in said.credits]


def test_artists_kept_apart_by_another_tag() -> None:
    """As MusicBrainz' own program writes them."""
    said = of(
        ARTIST="Rui Prado & Ana Reis feat. Olle Brandt",
        ARTISTS=["Rui Prado", "Ana Reis", "Olle Brandt"],
    )
    assert who(said) == [("artist", "Rui Prado"), ("artist", "Ana Reis"), ("guest", "Olle Brandt")]
    assert who(of(ARTIST="Tin/Drum", ARTISTS="Tin/Drum")) == [("artist", "Tin/Drum")]
    assert who(of(ARTISTS=["Rui Prado"])) == [("artist", "Rui Prado")]
    ids = [made.ID["Rui Prado"], made.ID["Ana Reis"]]
    said = of(ARTIST="Rui Prado ft. Ana Reis", MUSICBRAINZ_ARTISTID=ids)
    assert said.musicbrainz_ids == {"Rui Prado": ids[0], "Ana Reis": ids[1]}


def test_guests() -> None:
    for text, wanted in {
        "Salt (feat. Rui Prado & Ana Reis)": ("Salt", ["Rui Prado", "Ana Reis"]),
        "Salt [ft. Rui Prado] (Live)": ("Salt (Live)", ["Rui Prado"]),
        "Salt feat. Rui Prado, Ana Reis (Live)": ("Salt (Live)", ["Rui Prado", "Ana Reis"]),
        "Salt featuring Rui Prado": ("Salt", ["Rui Prado"]),
        "Salt (with Rui Prado)": ("Salt", ["Rui Prado"]),
        "Salt (With Strings)": ("Salt (With Strings)", []),
        "Dance (with Me)": ("Dance (with Me)", []),
        "Dance (with the choir)": ("Dance (with the choir)", []),
        "Six ft under": ("Six ft under", []),
        "A feat of strength": ("A feat of strength", []),
        "(feat. Rui Prado)": ("(feat. Rui Prado)", []),
    }.items():
        assert names.guests(text, title=True) == wanted, text
    assert names.guests("Ana Reis (With Olle Brandt)") == ("Ana Reis", ["Olle Brandt"])
    assert who(of(ARTIST="Ana Reis", TITLE="Salt (feat. Ana Reis)")) == [("artist", "Ana Reis")]


def test_names_that_are_one() -> None:
    same = [
        "The Paper Lanterns",
        "paper lanterns",
        "Paper Lanterns, The",
        "PAPER-LANTERNS",
        "Päper Lanterns",
    ]
    assert {names.key(one) for one in same} == {"paperlanterns"}
    assert names.key("Salt & Rope") == names.key("Salt and Rope") == names.key("Salt + Rope")
    assert names.key("!!!") == "!!!" and names.key("The The") == names.key("the the")
    assert names.key("Ana Reis") != names.key("Ana Reys")
    assert [names.sort_name(one) for one in ("The Lanterns", "A Boat", "Theodora", "Ana Reis")] == [
        "Lanterns, The",
        "Boat, A",
        "Theodora",
        "Ana Reis",
    ]


def test_the_number_of_the_disc_in_the_name() -> None:
    for text, wanted in {
        "Two Harbours (Disc 2)": ("Two Harbours", 2), "Two Harbours [CD 1]": ("Two Harbours", 1), "Two Harbours, Disc 2": ("Two Harbours", 2),
        "Two Harbours CD2": ("Two Harbours", 2), "Two Harbours (Disc 2: Rain)": ("Two Harbours", 2), "Two Harbours - Disc 2 of 3": ("Two Harbours", 2),
        "Disc 2": ("Disc 2", None), "Discovery": ("Discovery", None), "ACD 2": ("ACD 2", None),
    }.items():  # fmt: skip
        said = of(ALBUM=text).values
        assert (said["cx_album"], said.get("cx_disc_number")) == wanted, text
    assert of(ALBUM="Two Harbours (Disc 2)", DISCNUMBER="1").values["cx_disc_number"] == 1


def test_numbers_stars_and_codes() -> None:
    said = of(
        TRACKNUMBER="03/12",
        DISCNUMBER="A",
        COMPILATION="yes",
        BPM="96,5",
        ISRC="zz-abc-76-00001",
        LANGUAGE="und",
    ).values
    assert said == {
        "cx_track_number": 3,
        "cx_track_count": 12,
        "cx_is_compilation": 1,
        "cx_bpm": 96.5,
        "cx_isrc": "ZZABC7600001",
    }
    assert [
        of(RATING=one).values.get("cx_stars") for one in ("80", "4", "0.8", "0", "90", "400")
    ] == [4, 4, 4, None, 4.5, None]


def test_what_only_says_that_nothing_is_known() -> None:
    said = of(ARTIST="Unknown Artist", ALBUM="Unknown Album", TITLE="Salt")
    assert (said.credits, said.values) == ([], {"cx_title": "Salt"})
    assert (
        of(ALBUMARTIST="Various Artists").of_many
        and of(ALBUMARTIST="Various Artists").credits == []
    )


def test_what_disagrees_is_kept() -> None:
    said = of(
        LABEL="Quayside", PUBLISHER="Harbour", DATE="1981", YEAR="1981-05", RELEASEDATE="1982"
    )
    assert said.conflicts == {
        ("cx_label", "PUBLISHER"): "Harbour",
        ("cx_date_released", "DATE"): "1981",
        ("cx_date_released", "YEAR"): "1981-05",
    }


def test_episodes() -> None:
    said = of(
        True,
        "x",
        SHOW="Harbour Watch",
        ALBUM="Best of 1942",
        TITLE="Harbour Watch 42-06-17 The Last Boat",
        ARTIST="Edna Marsh",
        DATE="2003",
    )
    assert (said.values["cx_title"], said.values["cx_album"], said.values["cx_date"]) == (
        "The Last Boat",
        "Best of 1942",
        "2003",
    )
    assert who(said) == [("show", "Harbour Watch"), ("artist", "Edna Marsh")]
    said = of(
        True,
        "Harbour_Watch_42-06-17",
        ALBUM="Harbour Watch",
        ARTIST="Harbour Watch",
        BROADCASTDATE="1942",
        DATE="2003",
    )
    assert (said.values["cx_date"], said.values["cx_date_released"], who(said)) == (
        "1942-06-17",
        "2003",
        [("show", "Harbour Watch")],
    )
    assert "cx_title" not in said.values
