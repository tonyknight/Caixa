"""When a note was written (Rules, section 5)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Any, Callable, Optional

#: The properties that say when a note was written, the first one first.
WRITTEN = ("created", "date created", "created_at", "creation date", "date")

_DATE = re.compile(
    r"(\d{4})(?:([-/.])(\d{1,2})(?:\2(\d{1,2})(?:[T ]\s*(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,]\d+)?)?\s*(Z|[+-]\d{2}:?\d{2})?)?)?)?"
)
_LINK = re.compile(r"\[\[(?:[^\[\]|#]*/)?([^\[\]|#/]+)(?:[|#][^\[\]]*)?\]\]")
_MONTHS = "january february march april may june july august september october november december".split()
_DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()


@dataclass(frozen=True)
class When:
    """A moment, and how much of it is known: `second`, `minute`, `day`, `month` or `year`. What is known only to the day
    stands at midnight UTC, as with documents."""

    moment: datetime
    precision: str


def on_day(year: int, month: int = 1, day: int = 1, precision: str = "day") -> Optional[When]:
    try:
        return When(datetime(year, month, day, tzinfo=timezone.utc), precision)
    except ValueError:
        return None


def read(value: Any, zone: Optional[tzinfo] = None) -> Optional[When]:
    """The date a property says, or `None` when it cannot be told. A time without a zone is one of this computer (`zone`: of
    that one, for tests)."""
    said = str(value).strip() if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""
    link = _LINK.fullmatch(said)
    found = _DATE.fullmatch(link.group(1).strip() if link else said)
    if found is None or int(found.group(1)) < 1000:
        return None
    year, _sign, month, day, hour, minute, second, offset = found.groups()
    if hour is None:
        precision = "day" if day else "month" if month else "year"
        return on_day(int(year), int(month or 1), int(day or 1), precision)
    try:
        moment = datetime(int(year), int(month), int(day), int(hour), int(minute), int(second or 0))
        if offset:
            hours = 0 if offset == "Z" else int(offset[1:3]) * 60 + int(offset[-2:])
            moment = moment.replace(tzinfo=timezone(timedelta(minutes=-hours if offset[0] == "-" else hours)))
        elif zone is not None:
            moment = moment.replace(tzinfo=zone)
        else:
            moment = moment.astimezone()
    except (ValueError, OSError, OverflowError):
        return None
    return When(moment, "second" if second else "minute")


def written(said: dict[str, Any], zone: Optional[tzinfo] = None) -> Optional[When]:
    """What a note's properties say of when it was written."""
    from . import properties  # (here: YAML is needed for reading notes only)

    for name in WRITTEN:
        when = read(properties.get(said, name), zone)
        if when is not None:
            return when
    return None


# --- daily notes ---

#: What a daily note may be called by, as Moment.js writes it: the sign, and what it matches.
_PARTS = {
    "YYYY": r"(\d{4})", "YY": r"(\d{2})", "MMMM": f"({'|'.join(_MONTHS)})", "MMM": f"({'|'.join(m[:3] for m in _MONTHS)})",
    "MM": r"(\d{2})", "M": r"(\d{1,2})", "DD": r"(\d{2})", "D": r"(\d{1,2})", "Do": r"(\d{1,2})(?:st|nd|rd|th)",
    "dddd": f"(?:{'|'.join(_DAYS)})", "ddd": f"(?:{'|'.join(d[:3] for d in _DAYS)})",
}  # fmt: skip
_SIGNS = re.compile(r"\[([^\]]*)\]|(YYYY|YY|MMMM|MMM|MM|M|DD|Do|D|dddd|ddd)|(.)", re.S)
USUAL = "YYYY-MM-DD"


def daily(form: str = USUAL) -> Callable[[str], Optional[date]]:
    """What tells the day of a daily note from its address, for a vault that calls them by this form."""
    known = [one for one in (_compiled(USUAL), _compiled(form)) if one is not None]

    def day_of(address: str) -> Optional[date]:
        for parts, pattern in known:
            found = pattern.fullmatch(address)
            if found and (day := _day(parts, found.groups())):
                return day
        return None

    return day_of


def _compiled(form: str) -> Optional[tuple[list[str], re.Pattern[str]]]:
    parts: list[str] = []
    pattern = ""
    for words, sign, other in _SIGNS.findall(form.strip().strip("/")):
        if sign:
            pattern += _PARTS[sign]
            if "(?:" not in _PARTS[sign][:3]:
                parts.append(sign)
        elif other.isalpha():
            return None  # (a week, an hour: more than a day's name)
        else:
            pattern += re.escape(words or other)
    kinds = {part[0] for part in parts}
    return (parts, re.compile(f"(?:.*/)?{pattern}", re.I | re.S)) if kinds == {"Y", "M", "D"} else None


def _day(parts: list[str], said: tuple[str, ...]) -> Optional[date]:
    """The day that all parts of the name agree on."""
    found: dict[str, int] = {}
    for part, text in zip(parts, said):
        if part in ("MMMM", "MMM"):
            number = [month[: len(text)] for month in _MONTHS].index(text.lower()) + 1
        else:
            number = int(text)
        if part == "YY":
            number += 1900 if number > 68 else 2000
        if found.setdefault(part[0], number) != number:
            return None
    try:
        return date(found["Y"], found["M"], found["D"])
    except ValueError:
        return None
