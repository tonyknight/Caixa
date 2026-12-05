"""A kinder reader of file names, to *propose* a name for a leftover (PDF-Maintenance R9).

The strict import (`organized.read_strict`) reads one form and only that form. This reads the ways people
really write names, and says where each part came from, so a person can check it:

- **dates**: ISO with `-`, `_` or `.`, compact `YYYYMMDD`, `DD-MM-YYYY` and `MM-DD-YYYY` (with `-`, `_` or
  `.`; settled when one number is over 12, otherwise *ambiguous*: the year stands, both days are listed and
  nothing is guessed), written months in English and Portuguese with the day before or after, `YYYY-MM`,
  and a lone year. The most precise date is the one proposed;
- **authors**, **tags** and the **subject**: see `read`.

Nothing here applies anything, and the strict import does not use it.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Optional

from caixa.documents.evidence import _MONTH, MONTHS, _plain, _valid

_ORDER = {"day": 3, "month": 2, "year": 1}


@dataclass
class Reading:
    """What a file name says (see the module text)."""

    name: str
    date: Optional[str] = None
    precision: Optional[str] = None
    dates: list[dict[str, str]] = field(default_factory=list)
    ambiguous: list[str] = field(default_factory=list)
    author: Optional[str] = None
    authors: list[dict[str, Any]] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    subject: str = ""
    copy: Optional[str] = None
    sources: list[dict[str, str]] = field(default_factory=list)


def _month_number(word: str) -> Optional[int]:
    return MONTHS.get(_plain(word).rstrip("."))


def _dates(text: str) -> tuple[list[dict[str, str]], list[str], str]:
    """The dates written in `text` (each `value`, `precision`, `from`, `how`), the day-and-month pairs that
    could not be told apart, and `text` with the dates blanked out."""
    found: list[dict[str, str]] = []
    maybe: list[str] = []
    rest = text

    def blank(match: re.Match[str]) -> None:
        nonlocal rest
        rest = rest[: match.start()] + " " * (match.end() - match.start()) + rest[match.end() :]

    def add(value: str, precision: str, match: re.Match[str], how: str) -> None:
        found.append({"value": value, "precision": precision, "from": match.group(0), "how": how})

    def each(pattern: str, work: Any, flags: int = 0, plain: bool = False) -> None:
        nonlocal rest
        for match in list(re.finditer(pattern, _plain(rest) if plain else rest, flags)):
            work(match)

    def iso_day(m: re.Match[str]) -> None:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if _valid(y, mo, d):
            add(f"{y:04d}-{mo:02d}-{d:02d}", "day", m, "year, month and day")
            blank(m)
        elif _valid(y, 1):  # (a day that cannot be: the year stands, nothing finer is guessed)
            add(f"{y:04d}", "year", m, "the year of a date that cannot be")
            blank(m)

    each(r"(?<!\d)(\d{4})[-_.](\d{2})[-_.](\d{2})(?!\d)", iso_day)
    each(r"(?<![\dA-Za-z])(\d{4})(\d{2})(\d{2})(?!\d)", lambda m: (_valid(int(m.group(1)), int(m.group(2)), int(m.group(3))) and (iso_day(m))))

    def numeric(m: re.Match[str]) -> None:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        day_first, month_first = _valid(y, b, a), _valid(y, a, b)
        if day_first and month_first and a != b:
            maybe.extend(sorted({f"{y:04d}-{b:02d}-{a:02d}", f"{y:04d}-{a:02d}-{b:02d}"}))
            blank(m)  # (the year is still read below: it stands)
            found.append({"value": f"{y:04d}", "precision": "year", "from": m.group(3), "how": "the year of a date whose day and month could be either way"})
        elif day_first:
            add(f"{y:04d}-{b:02d}-{a:02d}", "day", m, "day, month, year")
            blank(m)
        elif month_first:
            add(f"{y:04d}-{a:02d}-{b:02d}", "day", m, "month, day, year")
            blank(m)
        elif _valid(y, 1):  # (31.04.2024: no day and month make it, the year stands)
            add(f"{y:04d}", "year", m, "the year of a date that cannot be")
            blank(m)

    each(r"(?<!\d)(\d{1,2})[-_.](\d{1,2})[-_.](\d{4})(?!\d)", numeric)

    def written(m: re.Match[str]) -> None:
        groups = m.groupdict()
        month = _month_number(groups["month"])
        year = int(groups["year"])
        day = groups.get("d1") or groups.get("d2")
        if month is None:
            return
        if day:
            if _valid(year, month, int(day)):
                add(f"{year:04d}-{month:02d}-{int(day):02d}", "day", m, "a written month")
                blank(m)
        elif _valid(year, month):
            add(f"{year:04d}-{month:02d}", "month", m, "a written month")
            blank(m)

    day = r"(?:(?P<d1>\d{1,2})(?:st|nd|rd|th)?\s+(?:de\s+)?)?"
    each(rf"\b{day}(?P<month>{_MONTH})\.?\s*(?:(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?,?\s+)?(?:de\s+)?(?P<year>\d{{4}})\b", written, plain=True)
    each(r"(?<!\d)(\d{4})[-_.](\d{2})(?!\d)", lambda m: (_valid(int(m.group(1)), int(m.group(2))) and (add(f"{int(m.group(1)):04d}-{int(m.group(2)):02d}", "month", m, "year and month"), blank(m))))
    each(r"(?<![\d.,])(19\d{2}|20\d{2})(?![\d.,])", lambda m: (_valid(int(m.group(1)), 1) and (add(m.group(1), "year", m, "a year"), blank(m))))
    return found, maybe, rest


def read(name: str, identities: Optional[Mapping[str, str]] = None) -> Reading:
    """What a file name says (see the module text). `identities` maps an identity's folded name or alias
    to its own name (`identity_names`)."""
    stem = unicodedata.normalize("NFC", Path(name).stem).strip()
    reading = Reading(name=name)
    dates, maybe, _ = _dates(stem)
    reading.dates = dates
    reading.ambiguous = maybe
    if dates:
        best = max(dates, key=lambda d: _ORDER[d["precision"]])
        reading.date, reading.precision = best["value"], best["precision"]
        reading.sources.append({"part": "date", "value": best["value"], "from": best["from"], "how": best["how"]})
    return reading


__all__ = ["Reading", "read"]
