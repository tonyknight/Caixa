"""Nested tags, as six programs write them."""

from __future__ import annotations

import pytest

from qfoto.nested import Nested, clean, read


@pytest.mark.parametrize(
    ("value", "separator", "paths"),
    [
        (
            ["Places|Portugal|Lisbon", "Family|Silva"],
            "|",
            ["Places|Portugal|Lisbon", "Family|Silva"],
        ),
        ("Places/Portugal", "/", ["Places|Portugal"]),
        (["Places/A|B"], "/", ["Places|A\u00a6B"]),
        (["2023/7", " / Trip /  "], "/", ["2023|7", "Trip"]),
        ([r"Places/Before\/After"], "/", ["Places|Before/After"]),
        (["Lisboa|Bele\u0301m", "Lisboa|Bel\u00e9m"], "|", ["Lisboa|Bel\u00e9m"]),
        (["", "|", " "], "|", []),
        (None, "|", []),
        (2023, "|", ["2023"]),
    ],
)
def test_paths(value: object, separator: str, paths: list[str]) -> None:
    assert [one.path for one in read(value, "x", separator)] == paths


def test_acdsee_counts_the_deepest_that_are_assigned() -> None:
    said = (
        '<Categories><Category Assigned="1">Places<Category Assigned="1">Portugal</Category>'
        '<Category Assigned="0">Spain</Category></Category><Category Assigned="1">Family</Category>'
        '<Category Assigned="0">Work</Category></Categories>'
    )
    assert [one.path for one in read(said, "acdsee", "xml")] == ["Places|Portugal", "Family"]
    assert read("<Categories><Category", "acdsee", "xml") == []


def test_what_was_written_is_kept() -> None:
    assert read(["Places/Portugal"], "digikam", "/") == [
        Nested(("Places", "Portugal"), "digikam", "Places/Portugal")
    ]


def test_text_is_clean() -> None:
    assert clean(" Bele\u0301m\0\0 ") == "Bel\u00e9m" and clean("a\udc00b") == "a?b"
