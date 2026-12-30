"""The properties of a note (Istanbul/Obsidian, Rules, section 2)."""

from __future__ import annotations

from typing import Any

import pytest
from note_vaults import HOSTILE

from caixa.obsidian.properties import get, split, texts


@pytest.mark.parametrize(
    "said, value",
    [
        ("place: Porto", "Porto"),
        ("place: 'Porto'", "Porto"),
        ("place:\n  - boat\n  - lake", ["boat", "lake"]),
        ("place: [boat, lake]", ["boat", "lake"]),
        ("place: 2020-08-21", "2020-08-21"),
        ("place: ", None),
        ("place: yes", "yes"),
        ("place: off", "off"),
        ("place: true", True),
        ("place: 12:30", "12:30"),
        ("place: 12", 12),
        ("place: 007", "007"),
        ("place: 1.10", "1.10"),
        ("place: 1.5", 1.5),
        ('place: "12"', "12"),
        ('place: "[[Boat]]"', "[[Boat]]"),
        ("place: [[Boat]]", "[[Boat]]"),
        ("place: [[Trips/Lake|the lake]]", "[[Trips/Lake|the lake]]"),
        ("place:\n  - [[Boat]]\n  - [[Lake]]", ["[[Boat]]", "[[Lake]]"]),
        ("place: |\n  one\n  two", "one\ntwo\n"),
        ('{"place": ["a", {"b": 1}]}', ["a", {"b": 1}]),
        ('{\n\t"place": "Porto"\n}', "Porto"),
    ],
)
def test_a_value(said: str, value: Any) -> None:
    properties, broken, rest = split(f"---\n{said}\n---\nThe note.\n")
    assert (properties, broken, rest) == ({"place": value}, "", "The note.\n")
    assert type(properties["place"]) is type(value)


@pytest.mark.parametrize(
    "said",
    [
        "title: [never closed",
        "title: Boat: the plan",
        "a: &a x\nb: *a",
        "a: !!python/object/apply:os.system ['true']",
        "a: !thing x",
        "a: " + "[" * 5000,
        "? [a, b]\n: c",
        '{"a": NaN}',
        "a: 1\n...\n--- x",
        "\ttabs: x",
    ],
)
def test_a_block_that_cannot_be_read_is_kept_as_it_is(said: str) -> None:
    assert split(f"---\n{said}\n---\nThe note.\n") == ({}, f"{said}\n", "The note.\n")


@pytest.mark.parametrize(
    "text",
    [
        "The note.\n---\na: b\n---\n",
        "\n---\na: b\n---\n",
        "---\nA line of words\n---\nMore\n",
        "---\n- a\n- b\n---\n",
        "---\na: b\n",
        "--- x\na: b\n---\n",
    ],
)
def test_what_is_no_block_stays_in_the_note(text: str) -> None:
    assert split(text) == ({}, "", text)


def test_an_empty_block() -> None:
    assert split("---\n---\nx") == ({}, "", "x") == split("---\n\n---\nx") == split("---  \n# only a remark\n---\nx")


def test_names_without_regard_to_capitals_and_under_their_old_names() -> None:
    assert get({"Tags": ["a"]}, "tags") == ["a"] == get({"tag": ["a"]}, "tags")
    assert get({"tags": None, "Tag": "a"}, "tags") == "a"
    assert get({"alias": "The boat"}, "aliases") == "The boat"
    assert get({"tagged": "a"}, "tags") is None


def test_lists_that_were_written_as_a_text() -> None:
    assert texts("boat, lake", r"[,\s]+") == ["boat", "lake"] == texts("boat lake", r"[,\s]+")
    assert texts(["the lake", 3, None, ""], r"[,\s]+") == ["the lake", "3"]
    assert texts("All of it, The lot", ",") == ["All of it", "The lot"]
    assert texts(None, ",") == []


def test_a_block_that_would_fill_the_memory_or_run_a_program() -> None:
    properties, broken, rest = split(HOSTILE["Bomb.md"])
    assert not properties and "os.system" in broken and rest == "x\n"
