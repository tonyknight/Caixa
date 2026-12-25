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
