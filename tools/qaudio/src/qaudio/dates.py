"""Dates, as far as they are known: `1976`, `1976-03`, `1976-03-14` (Rules, section 5)."""

from __future__ import annotations

import re
from datetime import date
from typing import NamedTuple

TAG = re.compile(r"(\d{4})(?:(?P<s>[-/.: ]?)(\d\d)(?:(?P=s)(\d\d))?)?(?:[T ].*)?")
YEAR = re.compile(r"(?<!\d)(1\d{3}|20\d\d)(?!\d)")

ALONE = r"(?<![^\W_])(?:{})(?![^\W_])"  # no letter and no number beside it
PART = r"\d\d|[xX?]{2}"  # a month or a day; `xx`: it is not known
YMD = rf"(?P<y>(?:1[89]|20)\d\d|\d\d)(?P<s>[-._ ]?)(?P<m>{PART})(?P=s)(?P<d>{PART})"
MDY = rf"(?P<m>{PART})(?P<s>[-._ ])(?P<d>{PART})(?P=s)(?P<y>(?:1[89]|20)\d\d|\d\d)"
WRITTEN = tuple(re.compile(ALONE.format(one)) for one in (YMD, MDY))
JOIN = " \t-–—_.,:;"


def _real(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _known(year: int, month: str, day: str, apart: bool) -> str | None:
    """As far as a name says it: `42-06-xx`, and `42-00-00` when its parts stand apart."""
    month_, day_ = (0 if not one.isdecimal() else int(one) or (0 if apart else -1) for one in (month, day))  # fmt: skip
    if month_ == 0:
        return str(year) if day_ == 0 else None
    if day_ == 0:
        return f"{year}-{month_:02}" if 1 <= month_ <= 12 else None
    return _real(year, month_, day_)


def parse(text: str) -> str | None:
    """The date in a tag; None when it says none. Zeros and days that cannot be are left out."""
    text = text.strip()
    found = TAG.fullmatch(text)
    if not found:
        alone = YEAR.search(text)
        return alone[1] if alone else None
    year, month, day = (int(one or 0) for one in (found[1], found[3], found[4]))
    if not 1000 <= year <= 2100:
        return None
    if month and (whole := _real(year, month, day or 1)):
        return whole if day else whole[:7]
    return f"{year}-{month:02}" if 1 <= month <= 12 else str(year)


def agree(one: str, other: str) -> bool:
    """Whether two dates say the same, one perhaps less of it."""
    return one.startswith(other) or other.startswith(one)


class Found(NamedTuple):
    date: str
    before: str  # what stands in front of it, and behind it, without what joined them
    after: str


def find(text: str) -> Found | None:
    """A date in a title or the name of a file, as far as it is known there."""
    readings: list[tuple[int, str, re.Match[str]]] = []
    for pattern in WRITTEN:
        for found in pattern.finditer(text):
            year = int(found["y"])
            if year < 100:  # two digits mean 1920 to 2019
                year += 1900 if year >= 20 else 2000
            if whole := _known(year, found["m"], found["d"], bool(found["s"])):
                readings.append((found.start(), whole, found))
                break
    if not readings:
        return None
    first = min(start for start, _whole, _found in readings)
    _start, whole, found = min(
        (one for one in readings if one[0] == first), key=lambda one: one[1]
    )  # the older
    before, after = text[: found.start()], text[found.end() :]
    if before.rstrip(JOIN).endswith(("(", "[")):
        before = before.rstrip(JOIN)[:-1]
        after = after.lstrip(JOIN).removeprefix(")").removeprefix("]")
    return Found(whole, before.strip(JOIN), after.strip(JOIN))
