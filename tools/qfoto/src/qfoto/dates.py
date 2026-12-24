"""The one parser that reads every date (Rules, section 4).

A date is the time the camera showed. It keeps how much of it is known, and is never moved to
another time zone. Nothing here looks at the computer's language or time zone.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo

PATTERN = re.compile(
    r"""
    (?P<year>[1-9]\d{3})
    (?: (?P<dash>[-:]?) (?P<month>\d\d)
        (?: (?P=dash) (?P<day>\d\d)
            (?: [T\ ] (?P<hour>\d\d) : (?P<minute>\d\d)
                (?: : (?P<second>\d\d) (?: [.,] (?P<fraction>\d+) )? )?
                \ ? (?P<offset> Z | [+-]\d\d(?: :?\d\d )? )?
            )?
        )?
    )?
    """,
    re.VERBOSE,
)
COMPACT_TIME = re.compile(r"(\d\d)(\d\d)(\d\d)(?=$|[+-])")
UNKNOWN_TIME = re.compile(r"[T ][ :]*$")  # how EXIF writes a day whose time is not known


@dataclass(frozen=True)
class Date:
    """What is known of a moment, from the year down."""

    year: int
    month: int | None = None
    day: int | None = None
    hour: int | None = None
    minute: int | None = None
    second: int | None = None
    fraction: str | None = None  # three digits
    offset: str | None = None  # such as +02:00

    @property
    def precision(self) -> str:
        for known, name in (
            (self.fraction, "subsecond"),
            (self.second, "second"),
            (self.minute, "minute"),
            (self.day, "day"),
            (self.month, "month"),
        ):
            if known is not None:
                return name
        return "year"

    @property
    def text(self) -> str:
        """As the database writes it: `2023-07-04T18:30:05.042`, `2019-07`, `1975`."""
        return self.whole + (f".{self.fraction}" if self.fraction is not None else "")

    @property
    def whole(self) -> str:
        """The same without the fraction of a second."""
        text = f"{self.year:04}"
        for mark, part in zip("--T::", (self.month, self.day, self.hour, self.minute, self.second)):
            if part is None:
                break
            text += f"{mark}{part:02}"
        return text


def parse(value: object) -> Date | None:
    """The date in a piece of metadata; None when it holds none, or an impossible one."""
    text = UNKNOWN_TIME.sub("", str(value if value is not None else "").replace("\0", "").strip())
    found = PATTERN.fullmatch(text)
    if not found:
        return None
    names = ("year", "month", "day", "hour", "minute", "second")
    numbers = [int(found[name]) if found[name] else None for name in names]
    try:
        year, month, day, hour, minute, second = numbers
        datetime(year or 1, 1 if month is None else month, 1 if day is None else day)
        datetime(2000, 1, 1, hour or 0, minute or 0, second or 0)
    except ValueError:
        return None
    fraction = found["fraction"]
    return Date(
        *(year or 1, month, day, hour, minute, second),
        fraction=three_digits(fraction) if fraction else None,
        offset=read_offset(found["offset"]),
    )


def three_digits(fraction: str) -> str:
    """A fraction of a second as three digits: `5` is `500`, `1234` is `123`."""
    return fraction[:3].ljust(3, "0")


def read_fraction(value: object) -> str | None:
    """The three digits of a sub-second tag, which may have come as a number."""
    text = str(value if value is not None else "").replace("\0", "").strip()
    return three_digits(text) if text.isascii() and text.isdigit() else None


def read_offset(value: object) -> str | None:
    """An offset from UTC as `+02:00`; None when there is none, or no such offset."""
    text = str(value or "").strip()
    if text == "Z":
        return "+00:00"
    found = re.fullmatch(r"([+-])(\d\d)(?::?(\d\d))?", text)
    if not found or int(found[2]) > 15 or int(found[3] or 0) > 59:
        return None
    return f"{found[1]}{found[2]}:{found[3] or '00'}"


def parse_iptc(date: object, time: object) -> Date | None:
    """IPTC writes the day and the time apart, sometimes with no marks between the numbers."""
    day = parse(date)
    if day is None or day.precision != "day":
        return day
    clock = COMPACT_TIME.sub(r"\1:\2:\3", str(time or "").strip(), count=1)
    return (parse(f"{day.whole} {clock}") if clock else None) or day


def in_zone(date: Date, zone: str) -> Date:
    """A moment given in UTC, as the clocks of a time zone showed it."""
    return _moved(date, ZoneInfo(zone))


def at_offset(date: Date, offset: str) -> Date:
    """A moment given in UTC, as clocks at an offset such as `+02:00` showed it."""
    gone = timedelta(hours=int(offset[1:3]), minutes=int(offset[4:]))
    return _moved(date, timezone(-gone if offset[0] == "-" else gone))


def _moved(date: Date, zone: tzinfo) -> Date:
    local = datetime.fromisoformat(date.whole).replace(tzinfo=timezone.utc).astimezone(zone)
    minutes = round((local.utcoffset() or timedelta()).total_seconds() / 60)
    return replace(
        date,
        year=local.year,
        month=local.month,
        day=local.day,
        hour=local.hour,
        minute=local.minute,
        second=None if date.second is None else local.second,
        offset=f"{'-' if minutes < 0 else '+'}{abs(minutes) // 60:02}:{abs(minutes) % 60:02}",
    )
