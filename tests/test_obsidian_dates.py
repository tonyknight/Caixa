"""When a note was written (Istanbul/Obsidian, Rules, section 5)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

import pytest

from caixa.obsidian.dates import daily, read, written

LISBON = timezone(timedelta(hours=1))


@pytest.mark.parametrize(
    "said, moment, precision",
    [
        ("2020-08-21", "2020-08-21T00:00:00+00:00", "day"),
        ("2020-08-21T10:30:00", "2020-08-21T10:30:00+01:00", "second"),
        ("2020-08-21 10:30", "2020-08-21T10:30:00+01:00", "minute"),
        ("2020-08-21T10:30:00Z", "2020-08-21T10:30:00+00:00", "second"),
        ("2020-08-21T10:30:00.250Z", "2020-08-21T10:30:00+00:00", "second"),
        ("2020-08-21T10:30:00+01:00", "2020-08-21T10:30:00+01:00", "second"),
        ("2020-08-21T10:30:00-0330", "2020-08-21T10:30:00-03:30", "second"),
        ("2020/08/21", "2020-08-21T00:00:00+00:00", "day"),
        ("2020.8.21", "2020-08-21T00:00:00+00:00", "day"),
        ("2020-08", "2020-08-01T00:00:00+00:00", "month"),
        (2020, "2020-01-01T00:00:00+00:00", "year"),
        (2020.08, "2020-08-01T00:00:00+00:00", "month"),
        ("[[2020-08-21]]", "2020-08-21T00:00:00+00:00", "day"),
        ("[[Journal/2020-08-21|that day]]", "2020-08-21T00:00:00+00:00", "day"),
        (" 2020-08-21 ", "2020-08-21T00:00:00+00:00", "day"),
    ],
)
def test_a_date_that_can_be_told(said: Any, moment: str, precision: str) -> None:
    when = read(said, LISBON)
    assert when is not None and (when.moment, when.precision) == (datetime.fromisoformat(moment), precision)


@pytest.mark.parametrize(
    "said",
    [
        "21/08/2020",
        "next summer",
        "2020-13-40",
        "2020-08-21T25:00",
        "",
        None,
        True,
        12,
        [2020],
        {"a": 1},
        "2020-08/21",
        "0000-00-00",
    ],
)
def test_a_date_that_cannot(said: Any) -> None:
    assert read(said, LISBON) is None


def test_a_time_without_a_zone_is_one_of_this_computer() -> None:
    when = read("2020-08-21 10:30")
    assert when is not None and when.moment == datetime(2020, 8, 21, 10, 30).astimezone()


@pytest.mark.parametrize(
    "properties, day",
    [
        ({"date": "2020-01-05", "created": "2020-01-01"}, 1),
        ({"date": "2020-01-05", "Date Created": "2020-01-02"}, 2),
        ({"date": "2020-01-05", "created_at": "2020-01-03", "creation date": "2020-01-04"}, 3),
        ({"date": "2020-01-05", "Creation Date": "2020-01-04"}, 4),
        ({"created": "some day", "date": "2020-01-05"}, 5),
        ({"modified": "2020-01-05"}, None),
    ],
)
def test_the_first_property_that_says_it(properties: dict[str, Any], day: Optional[int]) -> None:
    when = written(properties)
    assert (when.moment.day if when else None) == day


@pytest.mark.parametrize(
    "form, address, day",
    [
        ("YYYY-MM-DD", "Journal/2020-08-21", date(2020, 8, 21)),
        ("YYYY-MM-DD", "2020-08-21", date(2020, 8, 21)),
        ("YYYY-MM-DD", "2020-08-21 Dinner", None),
        ("YYYY-MM-DD", "2020-02-30", None),
        ("YYYY/MMMM/YYYY-MMM-DD", "Daily/2023/January/2023-Jan-01", date(2023, 1, 1)),
        ("YYYY/MMMM/YYYY-MMM-DD", "2023/January/2024-Jan-01", None),
        ("YYYY/MMMM/YYYY-MMM-DD", "Journal/2020-08-21", date(2020, 8, 21)),
        ("DD.MM.YYYY", "21.08.2020", date(2020, 8, 21)),
        ("DD.MM.YYYY", "21-08-2020", None),
        ("[Day] D, MMM YYYY", "Day 3, Mar 2021", date(2021, 3, 3)),
        ("dddd, MMMM Do YYYY", "Friday, August 21st 2020", date(2020, 8, 21)),
        ("ddd D-M-YY", "Fri 1-8-20", date(2020, 8, 1)),
        ("YYYY-[W]WW", "2020-W34", None),
        ("YYYY-[W]WW", "2020-08-21", date(2020, 8, 21)),
        ("YYYY-MM", "2020-08", None),
        ("", "2020-08-21", date(2020, 8, 21)),
    ],
)
def test_a_daily_note(form: str, address: str, day: Optional[date]) -> None:
    assert daily(form)(address) == day
