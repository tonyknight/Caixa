"""What is written in a video, by the values of the database (Schema, section 5).

Which tag feeds which value, and in what order, is in `data/sources.json`, not here. Nothing else is asked of a file:
what a shop wrote into it about the person who bought it is never read.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence

from qvideo import dates, nested
from qvideo.dates import Date
from qvideo.exiftool import Exiftool
from qvideo.nested import clean
from qvideo.words import words

VERSION = 1  # of this reader: when it goes up, a scan reads every video again once

EXIF_GROUPS = ("ExifIFD", "IFD0", "GPS")  # how exiftool names EXIF's parts
FIRST_YEAR = 1970  # before it, a camera's clock was never set
# Levels of a nested tag beneath which there are people.
PEOPLE = frozenset("people persons person family friends who faces relatives familie personen personnes personas pessoas família familia amigos".split())  # fmt: skip


@cache
def sources() -> dict[str, Any]:
    text = resources.files("qvideo").joinpath("data/sources.json").read_text("utf-8")
    table: dict[str, Any] = json.loads(text)
    return table


@cache
def asked(centre: str) -> tuple[str, ...]:
    """The tags to ask exiftool for, for a vault that is about an artist, or a day."""
    table = sources()
    tags: list[str] = [table["mark"]]
    for how in (table[centre], table["both"]):
        for name, places in how.items():
            tags += [f"{group}:{part}" for group in places for part in ("Make", "Model")] if name == "camera" else list(places)  # fmt: skip
    for tag in list(tags):
        tags += table["with"].get(tag, [])
    return tuple(dict.fromkeys(tags))


@dataclass(frozen=True)
class Said:
    """A value, and the tag it stands in."""

    value: Any
    source: str


@dataclass(frozen=True)
class Tagged:
    """A person or a subject that a field names."""

    name: str
    said_as: str  # person, subject
    source: str
    category: str | None = None  # the levels above it


@dataclass
class Written:
    """What a file says, and the XMP file beside it: for each column every value there is, the first asked first."""

    values: dict[str, list[Said]] = field(default_factory=dict)
    dates: list[Said] = field(default_factory=list)  # `Date`s, of a home video
    tags: list[Tagged] = field(default_factory=list)
    mark: str | None = None  # which a phone gives to a photo and its clip alike
    error: str | None = None

    def add(self, column: str, value: Any, source: str) -> None:
        if value is not None and value != "" and value != []:
            self.values.setdefault(column, []).append(Said(value, source))


class Tags:
    """One file's tags as exiftool read them, looked up by the names the Schema uses."""

    def __init__(self, read: Mapping[str, Any], beside: bool = False) -> None:
        self.read = read
        self.beside = beside

    def get(self, tag: str) -> Any:
        """A tag's value; None when it is absent or blank."""
        group, name = tag.split(":", 1)
        for one in EXIF_GROUPS if group == "EXIF" else (group,):
            value = self.read.get(f"{one}:{name}")
            if value is not None and value != "" and value != []:
                return value
        return None

    def text(self, tag: str) -> str:
        value = self.get(tag)
        return clean(value[0] if isinstance(value, list) else value) if value is not None else ""

    def source(self, tag: str) -> str:
        return f"beside: {tag}" if self.beside else tag


def _listed(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [] if value is None else [value]


def read(
    exiftool: Exiftool,
    paths: Sequence[Path],
    centre: str,
    zone: str,
    beside: Mapping[Path, Path] | None = None,
) -> list[Written]:
    """What a few files say. `beside`: the XMP file of each that has one."""
    sidecars = [(path, one) for path in paths if (one := (beside or {}).get(path))]
    found = exiftool.read([*paths, *(one for _path, one in sidecars)], asked(centre))
    others = {path: said for (path, _one), said in zip(sidecars, found[len(paths) :])}
    done = []
    for path, said in zip(paths, found):
        files = [Tags(said)]
        if path in others and "Error" not in others[path]:
            files.insert(0, Tags(others[path], beside=True))
        done.append(understood(files, centre, zone, str(said.get("Error") or "") or None))
    return done


def by_ffmpeg(tags: Mapping[str, str], container: str) -> Written:
    """What FFmpeg found written in a music video, for when exiftool is not installed."""
    group = "Matroska" if container in ("matroska", "webm") else "ItemList"
    names = {"title": "Title", "artist": "Artist", "genre": "Genre", "date": "DateReleased" if group == "Matroska" else "ContentCreateDate"}  # fmt: skip
    said = {f"{group}:{names[name]}": value for name, value in tags.items() if name in names}
    return understood([Tags(said)], "artist", "UTC")


def understood(files: Sequence[Tags], centre: str, zone: str, error: str | None = None) -> Written:
    """`files`: what the XMP file beside it says, when there is one, then what the video says."""
    table, written = sources(), Written(error=error)
    for file in files:
        for column, tags in (*table[centre].items(), *table["both"].items()):
            if column in ("cx_title", "cx_caption"):
                for tag in tags:
                    written.add(column, file.text(tag), file.source(tag))
            elif column == "artist":
                for tag in tags:
                    names = [clean(one) for one in _listed(file.get(tag))]
                    written.add(column, [one for one in names if one], file.source(tag))
            elif column == "genre":
                for tag in tags:
                    names = [clean(one) for all in _listed(file.get(tag)) for one in str(all).split(";")]  # fmt: skip
                    written.add(column, [one for one in names if one], file.source(tag))
            elif column == "cx_date":
                for tag in tags:
                    if date := dates.parse(file.get(tag)):
                        written.add(column, date.whole[:10], file.source(tag))
        _places(written, file, table["both"])
        written.mark = written.mark or file.text(table["mark"]) or None
        if centre == "day":
            written.dates += [Said(date, file.source(tag)) for tag, date in _dates(file, table["day"]["when"], zone)]  # fmt: skip
            written.tags += _people_and_subjects(file, table["day"])
    if centre == "day":
        written.tags = _once(written.tags)
    return written


# --- When ------------------------------------------------------------------------------------------


def _dates(file: Tags, tags: Sequence[str], zone: str) -> Iterator[tuple[str, Date]]:
    latest = datetime.now(timezone.utc) + timedelta(days=1)
    for tag in tags:
        date = dates.parse(file.get(tag))
        if date is None:
            continue
        if tag == "QuickTime:CreateDate" and date.hour is not None:
            own = dates.read_offset(file.get("QuickTime:TimeZone"))
            date = dates.in_zone(date, zone) if own is None else dates.at_offset(date, own)
        elif date.hour is not None and date.offset is None and tag == "EXIF:DateTimeOriginal":
            date = replace(date, offset=dates.read_offset(file.get("EXIF:OffsetTimeOriginal")))
        if date.year >= FIRST_YEAR and date.whole[:10] <= latest.strftime("%Y-%m-%d"):
            yield tag, date


# --- Where, with what, and how good -----------------------------------------------------------------


def _places(written: Written, file: Tags, table: Mapping[str, Any]) -> None:
    for tag in table["position"]:
        if found := position(file, tag):
            written.add("position", found, file.source(tag))
    parts = [file.text(tag) for tag in ("XMP-iptcCore:Location", "XMP-photoshop:City", "XMP-photoshop:State", "XMP-photoshop:Country")]  # fmt: skip
    first = next((tag for tag, part in zip(("XMP-iptcCore:Location", "XMP-photoshop:City", "XMP-photoshop:State", "XMP-photoshop:Country"), parts) if part), "")  # fmt: skip
    written.add("cx_place", ", ".join(dict.fromkeys(one for one in parts if one)), file.source(first))  # fmt: skip
    written.add("cx_place", file.text("Keys:LocationName"), file.source("Keys:LocationName"))
    for group in table["camera"]:
        make, model = file.text(f"{group}:Make"), file.text(f"{group}:Model")
        if make or model:
            written.add("camera", (make or None, model or None), file.source(f"{group}:Model" if model else f"{group}:Make"))  # fmt: skip
    for tag in table["cx_stars"]:
        try:
            stars = float(file.text(tag))
        except ValueError:
            continue
        if 0 < stars <= 5:
            written.add("cx_stars", stars, file.source(tag))


def position(file: Tags, tag: str) -> tuple[float, float, float | None] | None:
    """Latitude, longitude and height; None when it says none, or 0, 0."""
    if tag.endswith("GPSCoordinates"):
        parts = str(file.get(tag) or "").replace(",", " ").split()
    else:
        parts = [str(file.get(f"XMP-exif:{name}") or "") for name in ("GPSLatitude", "GPSLongitude", "GPSAltitude")]  # fmt: skip
        if str(file.get("XMP-exif:GPSAltitudeRef") or "0") == "1" and parts[2]:
            parts[2] = f"-{parts[2].lstrip('-')}"
    found = [_degrees(one) for one in parts[:3]]
    if len(found) < 2 or found[0] is None or found[1] is None or (found[0], found[1]) == (0, 0):
        return None
    if abs(found[0]) > 90 or abs(found[1]) > 180:
        return None
    return found[0], found[1], found[2] if len(found) > 2 else None


DEGREES = re.compile(r"(-?[\d.]+)(?:,([\d.]+))?(?:,([\d.]+))? ?([NSEW])?")


def _degrees(value: str) -> float | None:
    """`38,43.338N`, or `-9.1393`."""
    found = DEGREES.fullmatch(value.strip())
    try:
        parts = [float(found[n] or 0) for n in (1, 2, 3)] if found else []
    except ValueError:
        return None
    if not found:
        return None
    degrees = abs(parts[0]) + parts[1] / 60 + parts[2] / 3600
    below = found[4] in ("S", "W") or found[1].startswith("-")
    return round(-degrees if below else degrees, 8) + 0.0


# --- Who and what -----------------------------------------------------------------------------------


def _people_and_subjects(file: Tags, table: Mapping[str, Any]) -> list[Tagged]:
    found = [
        Tagged(name, "person", file.source(tag))
        for tag in table["person"]
        for one in (_in_regions(file.get(tag)) if "RegionInfo" in tag else _listed(file.get(tag)))
        if (name := clean(one))
    ]
    levels: set[str] = set()
    for tag, separator in table["nested"].items():
        for one in nested.read(file.get(tag), tag, separator):
            above, name = one.levels[:-1], one.levels[-1]
            person = any(set(words(level).split()) & PEOPLE for level in above)
            found.append(Tagged(name, "person" if person else "subject", file.source(tag), nested.SEPARATOR.join(above) or None))  # fmt: skip
            levels.update(key(level) for level in one.levels)
    # (programs that nest tags write each level among the plain keywords as well)
    found += [
        Tagged(name, "subject", file.source(tag))
        for tag in table["subject"]
        for one in _listed(file.get(tag))
        for part in (str(one).split(",") if not tag.startswith("XMP") else [one])
        if (name := clean(part)) and key(name) not in levels
    ]
    return found


def _in_regions(info: Any) -> list[Any]:
    """The names at the faces somebody marked, as two programs' ways of writing them say."""
    if not isinstance(info, Mapping):
        return []
    marked = [one for name in ("RegionList", "Regions") for one in _listed(info.get(name)) if isinstance(one, Mapping)]  # fmt: skip
    return [one.get("Name") or one.get("PersonDisplayName") or "" for one in marked if str(one.get("Type", "Face")) == "Face"]  # fmt: skip


def _once(tags: list[Tagged]) -> list[Tagged]:
    """Each tag once: the first that names it, a person before a subject, and the levels above it from whichever says them."""
    found: dict[str, Tagged] = {}
    for one in sorted(tags, key=lambda tag: tag.said_as != "person"):
        known = found.setdefault(key(one.name), one)
        if known.category is None and one.category:
            found[key(one.name)] = replace(known, category=one.category)
    return list(found.values())


def key(tag: str) -> str:
    """How tags are compared (Rules, section 7)."""
    return words(tag).replace(" ", "") or clean(tag).casefold()
