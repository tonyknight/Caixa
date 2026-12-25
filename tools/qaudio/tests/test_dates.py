"""Dates in tags, titles and names of files."""

import pytest

from qaudio import dates

TAGS = {
    "1976": "1976", "1976-03": "1976-03", "1976-03-14": "1976-03-14", "1976-00-00": "1976", "1976-02-00": "1976-02",
    "1976-02-30": "1976-02", "1976-13-01": "1976", "19760314": "1976-03-14", "1976/03/14": "1976-03-14",
    "2008-02-01T08:00:00Z": "2008-02-01", "1981-05-14 10:20:30": "1981-05-14", "0000": None, "": None, "soon": None,
    "c. 1976": "1976", "March 1976": "1976", "76": None, "9999": None,
}  # fmt: skip

NAMES = {
    "1942-06-17 The Last Boat": ("1942-06-17", "", "The Last Boat"),
    "42-06-17 The Last Boat": ("1942-06-17", "", "The Last Boat"),
    "The Last Boat 420617": ("1942-06-17", "The Last Boat", ""),
    "HW 19420617 - The Last Boat": ("1942-06-17", "HW", "The Last Boat"),
    "Harbour Watch (42.06.17) The Last Boat (ep 3)": (
        "1942-06-17",
        "Harbour Watch",
        "The Last Boat (ep 3)",
    ),
    "HW_1942_06_17_Boat": ("1942-06-17", "HW", "Boat"),
    "hw 06-17-1942": ("1942-06-17", "hw", ""),
    "hw 06-17-42 Boat": ("1942-06-17", "hw", "Boat"),
    "12-06-30 Fog": ("1930-12-06", "", "Fog"),  # not 2012
    "05-01-07 News": ("2005-01-07", "", "News"),
}

NONE = [
    "The Last Boat",
    "Episode 1234567",
    "42-13-17 Fog",
    "1942 Fog",
    "part 12-34-56",
    "hw420617x",
    "Opus 99-99-99",
]


@pytest.mark.parametrize("text, wanted", TAGS.items())
def test_in_tags(text: str, wanted: str | None) -> None:
    assert dates.parse(text) == wanted


@pytest.mark.parametrize("text, wanted", NAMES.items())
def test_in_names(text: str, wanted: tuple[str, str, str]) -> None:
    assert dates.find(text) == wanted


@pytest.mark.parametrize("text", NONE)
def test_what_is_no_date(text: str) -> None:
    assert dates.find(text) is None


def test_two_that_agree() -> None:
    assert dates.agree("1976", "1976-03") and dates.agree("1976-03", "1976-03")
    assert not dates.agree("1976", "1977-03") and not dates.agree("1976-04", "1976-03")
