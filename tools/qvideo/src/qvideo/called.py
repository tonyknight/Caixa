"""What the name of a file says, and that of a folder (Rules, sections 4 to 6).

Nothing here looks at a disk or at a database: a name goes in, and what it says comes out.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import date as day_of
from typing import Iterable, Iterator

from qvideo import names
from qvideo.dates import Date
from qvideo.metadata import key
from qvideo.words import words

FIRST_YEAR = 1890  # nothing was filmed before


@dataclass(frozen=True)
class Part:
    """A piece of a name: what stands in a pair of brackets, or between them."""

    kind: str  # "[", "(", or "" outside
    text: str


def parts(name: str) -> list[Part]:
    """A name in its pieces. A bracket that is never closed, or never opened, is not there."""
    found: list[Part] = []
    outside, at = "", 0
    while at < len(name):
        end = _closing(name, at) if name[at] in "[(" else None
        if end is None:
            outside += "" if name[at] in "[]()" else name[at]
            at += 1
            continue
        found += [Part("", _plain(outside)), Part(name[at], _plain(name[at + 1 : end]))]
        outside, at = "", end + 1
    found.append(Part("", _plain(outside)))
    return [one for one in found if one.kind or _says(one.text)]


def _closing(name: str, at: int) -> int | None:
    """Where the bracket that opens here is closed."""
    opens, closes, depth = name[at], "]" if name[at] == "[" else ")", 0
    for place in range(at, len(name)):
        depth += {opens: 1, closes: -1}.get(name[place], 0)
        if not depth:
            return place
    return None


def spaced(name: str) -> str:
    """In a name without a space, `_` stands for one."""
    name = unicodedata.normalize("NFC", name).strip()
    return name if " " in name else name.replace("_", " ").strip()


def _plain(text: str) -> str:
    return " ".join(text.split())


def _bare(text: str) -> str:
    """Without the signs that only stood between it and something else."""
    return _plain(text).strip(" -–—_")


def _says(text: str) -> bool:
    return any(one.isalnum() for one in text)


def _letters(text: str) -> bool:
    return any(one.isalpha() for one in text)


def may_be(year: int) -> bool:
    return FIRST_YEAR <= year <= day_of.today().year + 1


def date(year: str, month: str | None = None, day: str | None = None) -> Date | None:
    """Of an impossible day the month is kept, and of an impossible month the year."""
    if not may_be(int(year)):
        return None
    if month is None or not 1 <= int(month) <= 12:
        return Date(int(year))
    try:
        day_of(int(year), int(month), int(day or 0))
    except ValueError:
        return Date(int(year), int(month))
    return Date(int(year), int(month), int(day or 0))


# --- entertainment ---------------------------------------------------------------------------------

# A number in front is that of a track: before a bracket, with a zero, with a point, or before a dash and another.
NUMBERS = (
    re.compile(r"\d{1,3}\s*[-–—.)]?\s*(?=\[)"),
    re.compile(r"(?:0\d{1,2}[.)]?|\d{1,3}[.)])\s+(?:[-–—]\s+)?(?=\S)"),
    re.compile(r"\d{1,3}\s+[-–—]\s+(?=\S.*\s[-–—]\s)"),
)
DASH = re.compile(r"\s+[-–—]+\s+")
AT_THE_END = re.compile(r"\s*(?:\[([^\[\]]*)\]|\(([^()]*)\))\s*$")
WHEN = re.compile(r"(\d{4})(?:-(\d\d)(?:-(\d\d))?)?")


@dataclass
class Entertainment:
    """`[Artist] [Title] [Year]`, as far as a name says it."""

    artist: str | None = None
    guests: list[str] = field(default_factory=list)
    title: str | None = None
    date: str | None = None  # mostly a year
    notes: list[str] = field(default_factory=list)
    own: str = ""  # the name, to be the title when nothing else is


def entertainment(stem: str) -> Entertainment:
    own = unicodedata.normalize("NFC", stem).strip()
    name = spaced(own)
    for number in NUMBERS:
        if mark := number.match(name):
            own = name = name[mark.end() :]
            break
    if name.startswith("[") and (found := parts(name))[0].kind:
        artist, title, rest = _in_brackets(found)
    else:
        artist, title, rest = _with_a_dash(name)
    said = Entertainment(own=own)
    for text in rest:
        mark = WHEN.fullmatch(text)
        when = date(*mark.groups()) if mark and said.date is None else None
        if when is not None:
            said.date = when.whole
        elif guests := names.guests(f"x {text}")[1]:
            said.guests += guests
        else:
            said.notes.append(text)
    if artist is not None:
        whose, guests = names.guests(artist)
        said.artist, said.guests = someone(whose), guests + said.guests
    if title is None:
        if said.date is not None:  # `Low Tide (1978)`
            said.own = _bare(AT_THE_END.split(name)[0]) or own
        else:
            said.notes = []  # `loose (2)`: it is all one name
    elif title:
        said.title, guests = names.guests(title, title=True)
        said.guests = guests + said.guests
    return said


def _in_brackets(found: list[Part]) -> tuple[str | None, str | None, list[str]]:
    """The artist, the title, and what follows."""
    artist, rest = found[0].text, found[1:]
    # `[Artist] Title [1981]`: what stands outside is the title, unless a square bracket comes before it.
    square = next((at for at, one in enumerate(rest) if one.kind == "["), len(rest))
    those = [at for at, one in enumerate(rest) if one.kind or not names.guests(f"x {one.text}")[1]]
    outside = [at for at in those if at < square and not rest[at].kind]
    title = _bare(rest.pop((outside or those)[0]).text) if those else None
    return artist, title, [text for one in rest if (text := _bare(one.text))]


def _with_a_dash(name: str) -> tuple[str | None, str | None, list[str]]:
    behind: list[str] = []
    while (mark := AT_THE_END.search(name)) and name[: mark.start()].strip():
        behind.insert(0, _plain(mark[1] or mark[2] or ""))
        name = name[: mark.start()]
    halves = DASH.split(name.strip(), maxsplit=1)
    if len(halves) < 2 or not all(map(_says, halves)):
        return None, None, behind
    # (`12 - Low Tide` is a song on a record; a band called 311 stands in brackets)
    return halves[0] if _letters(halves[0]) else None, halves[1], behind


def someone(name: str) -> str | None:
    """A name, unless it only says that there is none, or that there are many."""
    name = _plain(name)
    nobody = not _says(name) or names.nobody(name) or names.key(name) in names.MANY
    return None if nobody else name


# What a folder is called that is named after no artist.
NOTHING = frozenset(
    """video videos movie movies film films clip clips media multimedia music musicvideos song songs concert concerts live recordings
    download downloads desktop documents incoming temp tmp backup backups old new misc various other others stuff things sort
    unsorted undated sorted entertainment library collection favorites favourites dvd dvds vhs tape tapes disc disk cd part vol volume
    tv youtube web internet rock pop jazz blues folk country soul funk disco punk metal classical reggae electronic dance rap hip hop
    indie alternative latin world my the and from of to all folder untitled hd sd uhd usb drive""".split()
)
COUNTED = re.compile(r"(?:disc|disk|cd|dvd|part|vol|tape)?\d+[sp]?")


def artist_of(folders: Iterable[str]) -> str | None:
    """The artist a file's folders are named after, the nearest first: those that only say what kind of thing
    lies in them, or when it was made, say nothing."""
    for folder in folders:
        found = parts(spaced(folder))
        within = found[:1] if found and found[0].kind == "[" else [one for one in found if not one.kind]  # fmt: skip
        name = _bare(" ".join(one.text for one in within))
        said = words(name).split()
        if said and not all(one in NOTHING or COUNTED.fullmatch(one) for one in said):
            return someone(name)
    return None


# --- home videos --------------------------------------------------------------------------------------

# What a phone or a program puts before the date in the names it gives.
MAKER = re.compile(
    r"(?:vid|mov|mvi|img|pxl|wp|win|dji|dsc|video|signal|screen[ _-]recording|whatsapp[ _]video)[ _-]+", re.IGNORECASE
)  # fmt: skip
WRITTEN = re.compile(
    r"(?P<open>[\[(]\s*)?(?P<year>\d{4})"
    r"(?:(?P<apart>-|[._ ](?=\d\d[._ ]\d\d(?!\d)))(?P<month>\d\d)(?:(?P=apart)(?P<day>\d\d))?)?(?!\d)"
)
TOGETHER = re.compile(
    r"(?P<year>\d{4})(?P<month>\d\d)(?P<day>\d\d)"
    r"(?:[ _T-]?(?P<hour>\d\d)(?P<minute>\d\d)(?P<second>\d\d)?\d{0,3})?(?!\d)"
)
CLOCK = re.compile(
    r"[\s_T,-]*(?:at\s+)?(?P<hour>\d\d?)(?P<by>[-.:h])(?P<minute>\d\d)(?:(?P=by)(?P<second>\d\d)(?!\d)|(?![-.:]?\w))"
    r"(?:\s(?P<half>[ap])\.?m\b\.?)?",
    re.IGNORECASE,
)
SHUT = re.compile(r"\s*[\])]")
AGAIN = re.compile(r"\s*[\[(]\s*(?=\d)")

CAMERA = re.compile(
    r"(?:IMG(?:[ _]?E)?|MVI|MOV|VID|DSC[FN]?|PXL|WP|WIN|DJI|GOPR|G[HXLPS]\d\d|MAH|MAQ|M2U|SAM|P|C|CIMG|HNI|STA|STB|WA|RPReplay[ _]Final)?"
    r"[ _-]?\d{3,}(?:[ _-](?:\d+|WA\d+|[A-Z]))*|(?:trim\.)?[0-9A-F]{8}(?:-[0-9A-F]{4}){3}-[0-9A-F]{12}",
    re.IGNORECASE,
)
# A number with at most a unit behind it, and what only says how sharp a picture is.
COUNT = re.compile(r"\d+(?:st|nd|rd|th|s|h|am|pm|min|sec|k|p|i|fps|x)?\d*|am|pm|hd|uhd|sd|[hx]26[45]|hevc")  # fmt: skip
MONTHS = frozenset(
    "january february march april may june july august september october november december"
    " jan feb mar apr jun jul aug sep sept oct nov dec".split()
)


@dataclass
class Home:
    """`(YYYY-MM-DD) HH-MM-SS [Tag Name]`, as far as a name says it."""

    date: Date | None = None  # with its time
    tags: list[str] = field(default_factory=list)
    title: str | None = None


def home(stem: str) -> Home:
    when, rest = _when(unicodedata.normalize("NFC", stem).strip())
    tags: dict[str, str] = {}
    outside = []
    for part in parts(rest):
        if not part.kind:
            outside.append(part.text)
            continue
        for tag in _tags(part.text):
            tags.setdefault(key(tag), tag)
    title = re.sub(r"\s+([,.;])", r"\1", _plain(spaced(" ".join(outside)))).strip(" -–—_,.;")
    named = _letters(title) and not CAMERA.fullmatch(title)
    return Home(when, list(tags.values()), title if named else None)


def _tags(text: str) -> Iterator[str]:
    """The tags in a bracket; another within it is one of its own."""
    found = parts(text)
    for one in ",".join(part.text for part in found if not part.kind).split(","):
        tag = one.strip(" -–—_.;")
        if is_tag(tag):
            yield tag
    for part in found:
        if part.kind:
            yield from _tags(part.text)


def is_tag(text: str) -> bool:
    """Whether it names something: not a number, a time, a date, or what a camera calls a file."""
    said = words(text).split()
    if not _letters(text) or CAMERA.fullmatch(text):
        return False
    dated = any(one[0].isdigit() for one in said)
    return not all(COUNT.fullmatch(one) or dated and one in MONTHS for one in said)


def _when(name: str) -> tuple[Date | None, str]:
    """The date in a name, with its time, and the name without it. One at the beginning comes first."""
    maker = MAKER.match(name)
    start = maker.end() if maker else 0
    if mark := TOGETHER.match(name, start):  # `VID_20230506_141000`
        when = date(mark["year"], mark["month"], mark["day"])
        if when is not None and when.day is not None:
            clock = mark["hour"] and _time(mark["hour"], mark["minute"], mark["second"])
            return _at(when, clock or None), name[mark.end() :]
    for mark in WRITTEN.finditer(name, start):
        at_the_start, opened = mark.start() == start, mark["open"]
        if not (at_the_start or opened or not name[mark.start() - 1].isalnum()):
            continue
        when = date(mark["year"], mark["month"], mark["day"])
        # Without a bracket a year alone is a number like any other, and elsewhere than in front, so is a month.
        needed = opened or mark["day"] and (at_the_start or when and when.day) or at_the_start and when and when.month  # fmt: skip
        if when is None or not needed:
            continue
        before, rest = name[: mark.start()] if not at_the_start else "", name[mark.end() :]
        shut = SHUT.match(rest) if opened else None
        if opened and not shut and when.day is None:
            continue  # `(1994 was a good year)`
        if shut:
            rest = rest[shut.end() :]
        if when.day is not None:
            within = AGAIN.match(rest)  # `(2004-07-04) (18-30)`
            clock = CLOCK.match(rest, within.end() if within else 0)
            time = _time(*clock.group("hour", "minute", "second", "half")) if clock else None
            if clock and time is not None:
                end = SHUT.match(rest, clock.end())
                if not within or end:
                    when, shut = _at(when, time), shut or end
                    rest = rest[(end or clock).end() :]
        if opened and not shut:  # `(2004-07-04, the evening)`
            rest = f"{opened}{rest}"
        return when, f"{before} {rest}"
    return None, name


def _time(
    hour: str, minute: str, second: str | None, half: str | None = None
) -> tuple[int, int, int | None] | None:
    hours = int(hour)
    if half and 1 <= hours <= 12:
        hours = hours % 12 + (12 if half.lower() == "p" else 0)
    if hours > 23 or int(minute) > 59 or int(second or 0) > 59:
        return None
    return hours, int(minute), int(second) if second else None


def _at(day: Date, time: tuple[int, int, int | None] | None) -> Date:
    if time is None:
        return day
    return replace(day, hour=time[0], minute=time[1], second=time[2])


YEAR = re.compile(r"(?<![^\W_])(\d{4})(?![^\W_])")


def date_of(folders: Iterable[str]) -> Date | None:
    """What a file's folders say of when it was taken, the nearest that says anything first:
    `1994`, `1994-08`, `Summer 1994`, `(1994-08-14) Regatta`."""
    for folder in folders:
        name = unicodedata.normalize("NFC", folder).strip()
        if (mark := WRITTEN.match(name)) and mark["month"]:
            if when := date(mark["year"], mark["month"], mark["day"]):
                return when
        years = {int(one) for one in YEAR.findall(name) if may_be(int(one))}
        if len(years) == 1:
            return Date(years.pop())
    return None


def as_it_came(stem: str, came: str) -> str:
    """The name to read, of a file that may have got a number behind its name because another had it already."""
    stem, came = (unicodedata.normalize("NFC", one) for one in (stem, came))
    mark = re.fullmatch(r"(.+) \d+", stem)
    cut = mark is not None and len(came.encode()) > 200 and came.startswith(mark[1])
    return came if mark and (mark[1] == came or cut) else stem
