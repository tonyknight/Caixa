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


def _fold(text: str) -> str:
    return " ".join(_plain(text).split())


def _not_an_author(text: str) -> bool:
    plain = _plain(text).strip(" .")
    return plain in MONTHS or not any(character.isalpha() for character in plain) or len(re.findall(r"[^\W\d_]", plain)) < 3


def identity_names(box: Any) -> dict[str, str]:
    """Every identity's name and aliases (folded: accents, case and spacing aside) to the identity's own
    name; a name two identities share is left out, as it names neither."""
    from caixa.documents.people import _names

    with box.master(read_only=True) as master:
        owners = {int(r[0]): str(r[1]) for r in master.connection.execute("SELECT id, name FROM people")}
        return {key: owners[person] for key, person in _names(master).items() if person is not None}


def read(name: str, identities: Optional[Mapping[str, str]] = None) -> Reading:
    """What a file name says: the best date (`_dates`), the authors (in brackets, an identity named
    anywhere in the name, or after a dash; the identity first, then the last in brackets, then the dash form),
    the tags in square brackets, the subject that is left, and a trailing copy number; `sources` says what
    each part was read from. `identities` maps an identity's folded name or alias to its own name."""
    known = dict(identities or {})
    stem = unicodedata.normalize("NFC", Path(name).stem).strip()
    reading = Reading(name=name)
    dates, maybe, rest = _dates(stem)
    reading.dates = dates
    reading.ambiguous = maybe
    if dates:
        best = max(dates, key=lambda d: _ORDER[d["precision"]])
        reading.date, reading.precision = best["value"], best["precision"]
        reading.sources.append({"part": "date", "value": best["value"], "from": best["from"], "how": best["how"]})

    def blank(span: tuple[int, int]) -> None:
        nonlocal rest
        rest = rest[: span[0]] + " " * (span[1] - span[0]) + rest[span[1] :]

    for match in list(re.finditer(r"\[([^\[\]]+)\]", rest)):  # the tags, each once
        tag = match.group(1).strip()
        inner = re.fullmatch(r"\(([^()]+)\)", tag)
        tag = inner.group(1).strip() if inner else tag
        if tag and tag not in reading.tags:
            reading.tags.append(tag)
            reading.sources.append({"part": "tag", "value": tag, "from": match.group(0), "how": "in square brackets"})
        blank(match.span())
    tail = re.search(r"\s*\((\d{1,3})\)\s*$", rest)  # a copy number: Receipt (2)
    if tail:
        reading.copy = f"({tail.group(1)})"
        blank(tail.span())
    groups: list[tuple[str, tuple[int, int]]] = []
    for match in list(re.finditer(r"\(([^()]+)\)", rest)):  # the brackets: authors, notes, months
        text = match.group(1).strip()
        if _plain(text).strip(" .") in MONTHS:
            blank(match.span())  # (a month in brackets is a date, not a name)
        elif not _not_an_author(text) or known.get(_fold(text)):  # (an identity's alias may be short: Zé)
            groups.append((text, match.span()))
    chosen: Optional[tuple[int, tuple[int, int]]] = None
    for text, span in groups:
        who = known.get(_fold(text))
        value = who or text
        if any(a["value"] == value for a in reading.authors):
            continue
        reading.authors.append({"value": value, "identity": who, "how": "in brackets"})
        if who is not None and chosen is None:
            chosen = (len(reading.authors) - 1, span)
        reading.sources.append({"part": "author", "value": value, "from": f"({text})", "how": "in brackets, an identity" if who else "in brackets"})
    bracket_spans = {a["value"]: span for (text, span), a in zip(groups, reading.authors, strict=False)}
    if chosen is None and reading.authors:
        chosen = (len(reading.authors) - 1, bracket_spans.get(reading.authors[-1]["value"], (0, 0)))
    if chosen is None or reading.authors[chosen[0]]["identity"] is None:  # an identity named anywhere in the name
        spaced = rest.replace("_", " ").replace("-", " ")
        for key in sorted((k for k in known if len(k) >= 4), key=len, reverse=True):
            span = _find_words(spaced, key)
            if span:
                who = known[key]
                reading.authors.append({"value": who, "identity": who, "how": "an identity named in the name"})
                reading.sources.append({"part": "author", "value": who, "from": rest[span[0] : span[1]], "how": "an identity named in the name"})
                blank(span)
                chosen = (len(reading.authors) - 1, (0, 0))
                break
    if chosen is None:  # after a dash, the weakest reading
        parts = [p for p in re.split(r"\s+[-–—]\s+", rest.strip(" -–—_")) if p.strip()]
        if len(parts) > 1 and _wordy(parts[-1]):
            text = parts[-1].strip()
            who = known.get(_fold(text))
            reading.authors.append({"value": who or text, "identity": who, "how": "after a dash"})
            reading.sources.append({"part": "author", "value": who or text, "from": text, "how": "after a dash"})
            rest = rest.replace(parts[-1], " ", 1)
            chosen = (len(reading.authors) - 1, (0, 0))
    if chosen is not None:
        reading.author = reading.authors[chosen[0]]["value"]
        if reading.authors[chosen[0]]["how"] == "in brackets":
            blank(chosen[1])
    subject = rest.replace("_", " ")
    subject = re.sub(r"\(\s*\)|\[\s*\]", " ", subject)
    subject = re.sub(r"\s+", " ", subject)
    reading.subject = subject.strip(" -–—_.,;:")
    return reading


def _wordy(part: str) -> bool:
    words = re.findall(r"[^\W\d_]+", _plain(part))
    from caixa.documents.evidence import TYPE_WORDS

    return sum(len(w) for w in words) >= 3 and not all(w in TYPE_WORDS for w in words)


def _find_words(text: str, needle: str) -> Optional[tuple[int, int]]:
    from caixa.documents.evidence import _find

    return _find(text, needle)


__all__ = ["Reading", "identity_names", "read"]
