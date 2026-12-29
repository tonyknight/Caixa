"""What is known of a video: the name first, then what is inside, then the folder."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any

import pytest
from video_family import HOME, MUSIC, Family, Made

from qvideo import metadata, names
from qvideo.answers import Answers
from qvideo.dates import parse
from qvideo.exiftool import Exiftool
from qvideo.known import Known, Tag, know
from qvideo.metadata import Said, Tagged, Written


def folders(path: str, brought: str) -> list[str]:
    return [one.name for one in PurePosixPath(path).parents if one.name] + [brought]


@pytest.fixture(scope="module")
def known(family: Family) -> dict[str, Known]:
    """What is known of every made-up video, by its path."""
    home = [family.home / made.path for made in HOME]
    music = [family.music / made.path for made in MUSIC]
    with Exiftool() as exiftool:
        said = metadata.read(exiftool, home, "day", "UTC", {family.home / "boat.mov": family.home / "boat.xmp"})  # fmt: skip
        more = metadata.read(exiftool, music, "artist", "UTC")
    return {
        made.path: know(centre, PurePosixPath(made.path).stem, one, folders(made.path, brought))
        for centre, brought, some, all_said in (("day", "home videos", HOME, said), ("artist", "music videos", MUSIC, more))
        for made, one in zip(some, all_said)
    }  # fmt: skip


COLUMNS = {"title": "cx_title", "date": "cx_date", "time": "cx_time", "offset": "cx_utc_offset", "note": "cx_note", "caption": "cx_caption", "camera": "cx_camera_model"}  # fmt: skip


@pytest.mark.parametrize(
    "made", [one for one in HOME + MUSIC if not one.left], ids=lambda made: made.path
)
def test_the_family(known: dict[str, Known], made: Made) -> None:
    """Everything that `video_family.py` says a file gives, and nothing else."""
    one, gives = known[made.path], made.gives
    assert {name: one.values.get(column) for name, column in COLUMNS.items()} == {name: gives.get(name) for name in COLUMNS}  # fmt: skip
    assert one.of("artist") == gives.get("artists", []) and one.of("guest") == gives.get(
        "guests", []
    )
    assert one.genres == gives.get("genres", [])
    assert [tag.name for tag in one.tags if tag.said_as is None] == gives.get("tags", [])
    assert [tag.name for tag in one.tags if tag.said_as == "person"] == gives.get("people", [])
    assert [tag.name for tag in one.tags if tag.said_as == "subject"] == gives.get("subjects", [])
    assert set(one.values) - {"cx_latitude", "cx_longitude", "cx_altitude", "cx_camera_make"} == {COLUMNS[name] for name in gives if name in COLUMNS}  # fmt: skip
    assert set(one.sources) >= set(one.values)


def test_where_it_came_from(known: dict[str, Known]) -> None:
    boat = known["2004/(2004-07-04) [Rui Prado] [Lake House] The boat.avi"]
    assert boat.sources == {"cx_title": "file name", "cx_date": "file name", "tag": "file name"}
    assert boat.conflicts == {("cx_date", "RIFF:DateCreated"): "2009-02-01"}
    tape = known["tapes/1994/tape 3.avi"]
    assert tape.sources["cx_date"] == "folder" and tape.conflicts == boat.conflicts
    assert known["bought.m4v"].sources["cx_title"] == "ItemList:Title"
    assert known["Marta Quill/rehearsal.mp4"].sources == {
        "artist": "folder",
        "cx_title": "file name",
    }


# --- entertainment ---


def music(
    stem: str, folders: list[str] | None = None, answers: Answers | None = None, **said: Any
) -> Known:
    """`said`: what is written inside, by its column."""
    written = Written({name: [Said(value, f"Tag:{name}")] for name, value in said.items()})
    return know("artist", stem, written, folders or ["music"], answers)


def test_the_name_comes_before_what_is_written() -> None:
    one = music("[Marta Quill] [Salt] [1983]", artist=["Rui Prado"], cx_title="SALT!", cx_date="1999", genre=["Folk", "folk", "Pop"])  # fmt: skip
    assert one.of("artist") == ["Marta Quill"] and one.values == {
        "cx_title": "Salt",
        "cx_date": "1983",
    }
    assert one.conflicts == {
        ("artist", "Tag:artist"): "Rui Prado",
        ("cx_date", "Tag:cx_date"): "1999",
    }
    assert one.genres == ["folk", "Pop"]
    same = music("[Marta Quill] [Salt] [1983]", artist=["MARTA QUILL"], cx_date="1983-05-02")
    assert not same.conflicts and same.values["cx_date"] == "1983"


def test_what_is_written_comes_before_the_folder() -> None:
    one = music("rehearsal", ["Marta Quill", "music"], artist=["Rui Prado feat. Ana Reis"], cx_title="Salt (Live)")  # fmt: skip
    assert one.of("artist") == ["Rui Prado"] and one.of("guest") == ["Ana Reis"]
    assert one.values["cx_title"] == "Salt (Live)"
    assert one.conflicts == {("artist", "folder"): "Marta Quill"}
    assert one.sources["guest"] == one.sources["artist"] == "Tag:artist"
    other = music("rehearsal", ["Marta Quill", "music"], artist=["Unknown Artist"])
    assert other.of("artist") == ["Marta Quill"] and other.values["cx_title"] == "rehearsal"
    brought = music(
        "rehearsal", ["Marta Quill"]
    )  # the folder that was brought says nothing of an artist
    assert not brought.credits


def test_a_title_may_stand_alone() -> None:
    one = music("Low Tide (1978)", ["Marta Quill", "music"])
    assert one.values == {"cx_title": "Low Tide", "cx_date": "1978"} and one.of("artist") == [
        "Marta Quill"
    ]
    assert music("[] [Salt] [1981]", ["Marta Quill", "music"]).of("artist") == ["Marta Quill"]


def test_a_name_that_the_owner_says_stands_for_several() -> None:
    said = Answers(several={"Rui Prado & Ana Reis": ["Rui Prado", "Ana Reis"]})
    one = music("[Rui Prado and Ana Reis] [Salt feat. Ana Reis]", answers=said)
    assert one.of("artist") == ["Rui Prado", "Ana Reis"] and not one.of("guest")
    assert music("[Rui Prado & Ana Reis] [Salt]").of("artist") == ["Rui Prado & Ana Reis"]


def test_a_year_that_cannot_be() -> None:
    assert "cx_date" not in music("[Marta Quill] [Salt]", cx_date="1601-01-01").values
    assert names.key("Marta Quill") == names.key("marta quill")


# --- when (D21) ---


@pytest.mark.parametrize(
    ("stem", "inside", "folder", "when", "source"),
    [
        ("(2004-07-04) 18-30-05", ["2009-02-01 10:00:00"], "1994", "2004-07-04 18:30:05", "file name"),
        ("(2004-07-04)", ["2004-07-04 18:30:05+01:00"], "x", "2004-07-04 18:30:05 +01:00", "file name"),
        ("(2004-07-04)", ["2009-02-01", "2004-07-04 18:30:05"], "x", "2004-07-04 18:30:05", "file name"),
        ("(2004-07-04) 18-30-05", ["2004-07-04 18:30:05+01:00"], "x", "2004-07-04 18:30:05 +01:00", "file name"),
        ("(2004-07-04) 18-30-05", ["2004-07-04 19:00:00+01:00"], "x", "2004-07-04 18:30:05", "file name"),
        ("(2004-07)", ["2004-07-09 18:30:05"], "x", "2004-07-09 18:30:05", "Tag:0"),
        ("(1994)", ["2009-02-01"], "x", "1994", "file name"),
        ("clip", ["2009-02-01 10:00:00"], "x", "2009-02-01 10:00:00", "Tag:0"),
        ("clip", ["2009-02-01 10:00:00"], "1994", "1994", "folder"),
        ("clip", ["2009-02-01 10:00:00", "1994-08-14 11:00:00"], "1994", "1994-08-14 11:00:00", "Tag:1"),
        ("clip", ["2009-02-01 10:00:00"], "2009", "2009-02-01 10:00:00", "Tag:0"),
        ("clip", ["2009-02-01 10:00:00"], "2011", "2009-02-01 10:00:00", "Tag:0"),
        ("clip", [], "Summer 1994", "1994", "folder"),
        ("clip", [], "x", None, None),
    ],
)  # fmt: skip
def test_the_order_in_which_a_date_is_looked_for(
    stem: str, inside: list[str], folder: str, when: str | None, source: str | None
) -> None:
    dates = [Said(parse(one), f"Tag:{n}") for n, one in enumerate(inside)]
    one = know("day", stem, Written(dates=dates), [folder, "home videos"])
    said = [one.values.get(column) for column in ("cx_date", "cx_time", "cx_utc_offset")]
    assert (" ".join(filter(None, said)) or None, one.sources.get("cx_date")) == (when, source)


def test_a_date_that_was_not_used_is_kept() -> None:
    dates = [Said(parse("2009-02-01 10:00:00"), "Tag:a"), Said(parse("1994-01-02"), "Tag:b")]
    one = know("day", "(1994) Summer", Written(dates=dates), ["x"])
    assert one.values["cx_date"] == "1994-01-02"
    assert one.conflicts == {("cx_date", "Tag:a"): "2009-02-01 10:00:00"}


# --- tags ---


def test_a_tag_in_the_name_and_in_a_field_is_one() -> None:
    fields = [
        Tagged("ana cruz", "person", "XMP:People", "Family"),
        Tagged("Regatta", "subject", "XMP:Subject"),
    ]
    one = know("day", "[Ana Cruz] [Lake House]", Written(tags=fields), ["x"])
    assert one.tags == [
        Tag("Ana Cruz", "person", "Family"),
        Tag("Lake House"),
        Tag("Regatta", "subject"),
    ]
    assert one.sources["tag"] == "file name"
