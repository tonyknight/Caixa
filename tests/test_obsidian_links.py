"""Where a link leads (Istanbul/Obsidian, Rules, section 3)."""

from __future__ import annotations

import unicodedata
from typing import Optional

import pytest

from caixa.obsidian.links import Places, address, heading, is_file

NOTES = [
    "Boat.md", "Projects/Boat.md", "Trips/Lake.md", "Trips/Projects/Boat.md", "Trips/2020/Rope.md", "Old/Rope.md", "Old/Deep/Sail.md",
    "Two/Deep/Sail.md", "Two/Sail.md", "Version 2.0.md", "\u00c1gua.md", "Archive/LOUD.MD", "Same.md", "same.md", "Notes.md.md",
]  # fmt: skip


@pytest.mark.parametrize(
    "target, source, to",
    [
        ("Boat", "Trips/Lake.md", "Boat.md"),
        ("Boat.md", "Trips/Lake.md", "Boat.md"),
        ("bOAT", "Trips/Lake.md", "Boat.md"),
        ("Projects/Boat", "Trips/Lake.md", "Projects/Boat.md"),
        ("projects/boat.MD", "Trips/Lake.md", "Projects/Boat.md"),
        ("./Projects/Boat", "Trips/Lake.md", "Trips/Projects/Boat.md"),
        ("../Projects/Boat", "Trips/Lake.md", "Projects/Boat.md"),
        ("../../Boat", "Trips/Lake.md", None),
        ("./Boat", "Trips/Lake.md", None),
        ("2020/Rope", "Trips/Lake.md", "Trips/2020/Rope.md"),
        ("Rope", "Trips/2020/Day.md", "Trips/2020/Rope.md"),
        ("Rope", "Boat.md", "Old/Rope.md"),
        ("Deep/Sail", "Boat.md", "Old/Deep/Sail.md"),
        ("Sail", "Boat.md", "Two/Sail.md"),
        ("/Boat", "Trips/Projects/Boat.md", "Boat.md"),
        ("/Rope", "Boat.md", None),
        ("oat", "Boat.md", None),
        ("Version 2.0", "Boat.md", "Version 2.0.md"),
        (unicodedata.normalize("NFD", "\u00e1gua"), "Boat.md", "\u00c1gua.md"),
        ("agua", "Boat.md", None),
        ("loud", "Boat.md", "Archive/LOUD.MD"),
        ("same", "Boat.md", "same.md"),
        ("Same", "Boat.md", "Same.md"),
        ("SAME", "Boat.md", "Same.md"),
        ("Notes.md", "Boat.md", "Notes.md.md"),
        ("", "Trips/Lake.md", "Trips/Lake.md"),
        (" Boat ", "Trips/Lake.md", "Boat.md"),
        ("Winter", "Boat.md", None),
    ],
)
def test_where_a_link_leads(target: str, source: str, to: Optional[str]) -> None:
    assert Places(NOTES).find(target, source) == to


def test_a_link_into_a_folder_from_the_notes_own() -> None:
    assert (
        Places([n for n in NOTES if n != "Projects/Boat.md"]).find("Projects/Boat", "Trips/Lake.md") == "Trips/Projects/Boat.md"
    )
    assert Places(["Old/Projects/Boat.md"]).find("Projects/Boat", "Trips/Lake.md") == "Old/Projects/Boat.md"


def test_files_and_addresses() -> None:
    assert is_file("boat.jpg") and is_file("Files/Plan.CANVAS") and is_file("Books.base")
    assert not is_file("Version 2.0") and not is_file("Mr. Smith") and not is_file("a.jpg/b") and not is_file("jpg")
    assert address("A/Boat.MD") == "A/Boat" and address("Boat.jpg") == "Boat.jpg"


HEADINGS = [(1, "Boat"), (2, "Costs"), (3, "2020"), (3, "2021: the **new** sail"), (2, "Sails"), (3, "2020"), (2, "Costs")]


@pytest.mark.parametrize(
    "place, number",
    [
        ("Costs", 1),
        ("costs", 1),
        ("Costs#2020", 2),
        ("Sails#2020", 5),
        ("2020", 2),
        ("Boat#2020", 2),
        ("2021 the new sail", 3),
        ("2021: the **new** sail", 3),
        ("Sails#2021 the new sail", None),
        ("Costs#Sails", None),
        ("Paint", None),
        ("", None),
    ],
)
def test_which_heading(place: str, number: Optional[int]) -> None:
    assert heading(HEADINGS, place) == number
