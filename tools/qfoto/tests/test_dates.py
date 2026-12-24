"""The one date parser, by its table (`photos/dates.json`)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from qfoto import dates

TABLE = Path(__file__).resolve().parent / "photos" / "dates.json"


def told(value: object) -> list[object]:
    date = dates.parse(value)
    return [value, None] if date is None else [value, date.text, date.precision, date.offset]


def test_every_date_in_the_table() -> None:
    table = json.loads(TABLE.read_text("utf-8"))
    assert len(table) >= 20
    assert [told(row[0]) for row in table] == table


@pytest.mark.parametrize(
    "zone, language",
    [("Pacific/Kiritimati", "de_DE.UTF-8"), ("America/St_Johns", "ja_JP.UTF-8"), ("UTC", "C")],
)
def test_the_same_in_every_language_and_time_zone(zone: str, language: str) -> None:
    program = (
        "import json, sys, locale\n"
        "try: locale.setlocale(locale.LC_ALL, '')\n"
        "except locale.Error: pass\n"
        "from qfoto import dates\n"
        "table = json.load(open(sys.argv[1], encoding='utf-8'))\n"
        "texts = [getattr(dates.parse(row[0]), 'text', None) for row in table]\n"
        "assert texts == [row[1] for row in table]\n"
        "assert dates.in_zone(dates.parse('2023-07-04T16:30:05'), 'Europe/Lisbon').text"
        " == '2023-07-04T17:30:05'\n"
    )
    environment = {**os.environ, "TZ": zone, "LC_ALL": language, "LANG": language}
    subprocess.run([sys.executable, "-c", program, str(TABLE)], check=True, env=environment)


def test_iptc_writes_the_day_and_the_time_apart() -> None:
    def text(day: object, time: object) -> tuple[str, str | None] | None:
        date = dates.parse_iptc(day, time)
        return date and (date.text, date.offset)

    assert text("20230704", "183005+0200") == ("2023-07-04T18:30:05", "+02:00")
    assert text("2023:07:04", "18:30:05-08:00") == ("2023-07-04T18:30:05", "-08:00")
    assert text("2023:07:04", "18:30:05") == ("2023-07-04T18:30:05", None)
    assert text("2023:07:04", None) == ("2023-07-04", None)
    assert text("2023:07:04", "nonsense") == ("2023-07-04", None)
    assert text("0000:00:00", "18:30:05") is None


def test_a_moment_in_utc_as_the_clocks_of_a_place_showed_it() -> None:
    def there(value: str, zone: str) -> tuple[str, str | None]:
        date = dates.parse(value)
        assert date is not None
        moved = dates.in_zone(date, zone)
        return moved.text, moved.offset

    assert there("2023:07:04 16:30:05", "America/New_York") == ("2023-07-04T12:30:05", "-04:00")
    assert there("2023:12:31 23:30:00", "Asia/Kolkata") == ("2024-01-01T05:00:00", "+05:30")


def test_sub_seconds_are_a_decimal_fraction() -> None:
    read = [
        dates.read_fraction(v) for v in ("5", "05", "123", "1234", "0", 42, " 7 ", "", None, "x")
    ]
    assert read == ["500", "050", "123", "123", "000", "420", "700", None, None, None]
