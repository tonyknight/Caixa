"""How collections name episodes: whose show it is, when it was on, which one it is, and what it is called."""

from __future__ import annotations

from typing import Any

import pytest

from qaudio import tags
from qaudio.raw import Raw

HERE = {"ALBUM": "Harbour Watch"}
BOAT = ("Harbour Watch", "1942-06-17", 12, "The Last Boat")

NAMES: dict[str, tuple[Any, ...]] = {  # of files without a tag
    "Harbour Watch 42-06-17 (012) The Last Boat": BOAT,
    "Harbour_Watch_42-06-17_ep012_The_Last_Boat": BOAT,
    "Harbour Watch 420617 012 The Last Boat": BOAT,
    "Harbour Watch - 1942-06-17 - #12 The Last Boat_32-22": BOAT,
    "Harbour Watch 42-06-17 The Last Boat (ep 12)": BOAT,
    "Harbour Watch 42-06-17 123 The Last Boat": (*BOAT[:2], 123, "The Last Boat"),
    "Harbour Watch 42-06-17 The Last Boat": (*BOAT[:2], None, "The Last Boat"),
    "Harbour Watch 42-xx-xx The Last Boat": ("Harbour Watch", "1942", None, "The Last Boat"),
    "Harbour Watch 42-06-00 The Last Boat": ("Harbour Watch", "1942-06", None, "The Last Boat"),
    "Harbour Watch 42xxxx (012) The Last Boat": ("Harbour Watch", "1942", 12, "The Last Boat"),
    "Harbour Watch 42-06-17 39 Steps": (*BOAT[:2], None, "39 Steps"),
    "Harbour Watch 42-06-17 (1984)": (*BOAT[:2], None, "(1984)"),
    "hw_1942_06_17_012": (None, "1942-06-17", 12, "Episode 12"),
    "HW 42-06-17 The Last Boat": (None, "1942-06-17", None, "The Last Boat"),
    "The Last Boat 06-17-42": (None, "1942-06-17", None, "The Last Boat"),
    "012 The Last Boat": (None, None, 12, "The Last Boat"),
    "The Last Boat": (None, None, None, None),  # (the file's name is shown)
}
TAGS: list[tuple[dict[str, str], str, tuple[Any, ...]]] = [
    ({**HERE, "TITLE": "42-06-17 (012) The Last Boat"}, "x", BOAT),
    ({**HERE, "TITLE": "Harbour Watch 42-06-17 ep12 The Last Boat"}, "x", BOAT),
    ({**HERE, "TITLE": "Harbour Watch - The Last Boat"}, "x", ("Harbour Watch", None, None, "The Last Boat")),
    (HERE, "Harbour Watch - 012 - The Last Boat", ("Harbour Watch", None, 12, "The Last Boat")),
    ({**HERE, "TITLE": "100 Nights"}, "x", ("Harbour Watch", None, None, "100 Nights")),
    ({**HERE, "TITLE": "The Last Boat", "DATE": "1942-06-17"}, "hw 1942 (012)", (*BOAT[:2], None, "The Last Boat")),
    ({**HERE, "TITLE": "The Last Boat", "DATE": "1942-06"}, "hw 42-xx-xx", ("Harbour Watch", "1942-06", None, "The Last Boat")),
    ({"ALBUM": "Old Time Radio", "ARTIST": "Harbour Watch", "TITLE": "The Last Boat"}, "x", ("Harbour Watch", None, None, "The Last Boat")),
    ({"ALBUM": "Harbour Watch (1942)", "TITLE": "The Last Boat"}, "x", ("Harbour Watch", "1942", None, "The Last Boat")),
    ({"ALBUM": "Harbour Watch 1942-43", "TITLE": "The Last Boat"}, "x", ("Harbour Watch", None, None, "The Last Boat")),
    ({"ALBUM": "HarbourWatch 1942", "TITLE": "The Last Boat"}, "HW 43-01-05", ("HarbourWatch", "1943-01-05", None, "The Last Boat")),
]  # fmt: skip


BY_ARTIST: list[tuple[dict[str, str], str]] = (
    [  # who it is by comes before all else that could name the show
        ({"ARTIST": "Harbour Watch", "ALBUM": "Mystery Hour", "SHOW": "Another"}, "Harbour Watch"),
        ({"ARTIST": "Harbour Watch feat. Edna Marsh", "ALBUM": "Mystery Hour"}, "Harbour Watch"),
        (
            {"ARTIST": "Old Time Radio", "ALBUMARTIST": "Harbour Watch", "ALBUM": "Mystery Hour"},
            "Harbour Watch",
        ),
        (
            {"ARTIST": "Various Artists", "SHOW": "Harbour Watch", "ALBUM": "Mystery Hour"},
            "Harbour Watch",
        ),
        ({"ARTIST": "Unknown Artist", "ALBUM": "Harbour Watch"}, "Harbour Watch"),
    ]
)
FOLDERS: list[tuple[str, str, str | None]] = (
    [  # the folders a file without a tag lies in, its name, and its show
        ("Harbour Watch", "The Last Boat", "Harbour Watch"),
        ("OTR/Harbour_Watch/Season 2", "The Last Boat", "Harbour Watch"),
        ("Harbour Watch/1942", "HW 42-06-17 The Last Boat", "Harbour Watch"),
        ("Harbour Watch/1942-43", "The Last Boat", "Harbour Watch"),
        ("Harbour Watch 1942", "The Last Boat", "Harbour Watch"),
        ("Harbour Watch/Undated", "The Last Boat", "Harbour Watch"),
        (
            "Detective",
            "Harbour Watch 42-06-17 The Last Boat",
            "Harbour Watch",
        ),  # its own name says more
        ("Old Time Radio", "The Last Boat", None),
        ("Unsorted", "The Last Boat", None),
        ("Downloads", "The Last Boat", None),
        ("", "The Last Boat", None),
    ]
)


def read(stem: str, said: dict[str, str]) -> tuple[Any, ...]:
    raw = Raw("named")
    for name, value in said.items():
        raw.add(name, value)
    made = tags.make(raw, stem, True)
    show = made.of("show")
    of = made.values.get
    return show[0] if show else None, of("cx_date"), of("cx_track_number"), of("cx_title")


@pytest.mark.parametrize("stem, wanted", NAMES.items())
def test_names_of_files(stem: str, wanted: tuple[Any, ...]) -> None:
    assert read(stem, {}) == wanted


@pytest.mark.parametrize("said, stem, wanted", TAGS)
def test_tags(said: dict[str, str], stem: str, wanted: tuple[Any, ...]) -> None:
    assert read(stem, said) == wanted


@pytest.mark.parametrize("said, wanted", BY_ARTIST)
def test_a_show_is_who_it_is_by(said: dict[str, str], wanted: str) -> None:
    assert read("x", {**said, "TITLE": "The Last Boat"})[0] == wanted


def test_the_year_of_an_album_that_is_the_show() -> None:
    said = {"ARTIST": "Harbour Watch", "ALBUM": "Harbour Watch 1942", "TITLE": "The Last Boat"}
    assert read("x", said) == ("Harbour Watch", "1942", None, "The Last Boat")
    assert read("x", said | {"DATE": "1943-01-05"})[1] == "1943-01-05"


@pytest.mark.parametrize("folders, stem, wanted", FOLDERS)
def test_the_folder_says_whose_it_is_when_nothing_else_does(folders: str, stem: str, wanted: str | None) -> None:  # fmt: skip
    made = tags.make(Raw("named"), stem, True, [one for one in folders.split("/") if one])
    assert made.of("show") == ([wanted] if wanted else [])
    by_name = "Harbour Watch" in stem
    assert made.sources.get("show") == (("file name" if by_name else "folder") if wanted else None)


def test_a_tag_comes_before_the_folder_and_music_has_no_such_thing() -> None:
    raw = Raw("named")
    raw.add("ARTIST", "Harbour Watch")
    assert tags.make(raw, "x", True, ["Detective"]).of("show") == ["Harbour Watch"]
    assert tags.make(Raw("named"), "x", False, ["Harbour Watch"]).credits == []
