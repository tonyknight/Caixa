"""What a photo says about itself, in the database's columns (Schema, sections 5 to 7).

Which tag feeds which column, and in what order, is in `data/cx_value_sources.json`, not here.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, replace
from functools import cache
from importlib import resources
from typing import Any, Callable, Iterator, Mapping, Sequence

from qfoto import dates, nested, regions
from qfoto.dates import Date
from qfoto.nested import Nested, clean
from qfoto.regions import Region

VERSION = 1  # of this reader: when it goes up, a scan reads every photo again once

CLOCK = "QuickTime:CreateDate"  # by the clock of the camera, in UTC
CLOCK_BEGINS = 1904  # the year it counts from: one that was never set says so
EXIF_GROUPS = ("ExifIFD", "IFD0", "GPS", "InteropIFD")  # how exiftool's `-G1` names EXIF's parts


@cache
def sources() -> dict[str, Any]:
    """The mapping table of the Schema, section 6."""
    text = resources.files("qfoto").joinpath("data/cx_value_sources.json").read_text("utf-8")
    table: dict[str, Any] = json.loads(text)
    return table


class Tags:
    """One file's tags as exiftool read them, looked up by the names the Schema uses."""

    def __init__(self, read: Mapping[str, Any], sidecar: bool = False) -> None:
        self.read = read
        self.sidecar = sidecar

    def get(self, tag: str) -> Any:
        """A tag's value; None when it is absent or blank."""
        group, name = tag.split(":", 1)
        for one in EXIF_GROUPS if group == "EXIF" else (group,):
            value = self.read.get(f"{one}:{name}")
            if value is not None and value != "" and value != []:
                return value
        if name.startswith("LocationCreated"):  # a field of a structure
            places = _listed(self.read.get(f"{group}:LocationCreated"))
            fields = [one.get(name[15:]) for one in places if isinstance(one, Mapping)]
            return next((one for one in fields if one), None)
        return None


def _listed(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [] if value is None else [value]


def ranked(
    tags: Sequence[str], files: Sequence[Tags], writable: bool
) -> Iterator[tuple[Tags, str]]:
    """Where to look for a value, best first: the photo, then its sidecars. For a type qfoto cannot
    write into, editing programs write a sidecar, so its XMP comes before the photo's own (Schema,
    section 6). Where IPTC was changed after XMP was written, IPTC comes first."""
    photo, sidecars = files[0], files[1:]
    order = list(tags)
    if _stale_xmp(photo):
        order.sort(key=lambda tag: not tag.startswith("IPTC:"))
    if writable:
        yield from ((file, tag) for file in files for tag in order)
        return
    beside = False
    for tag in order:
        if tag.startswith("XMP") and not beside:
            yield from ((file, one) for file in sidecars for one in order if one.startswith("XMP"))
            beside = True
        yield photo, tag


def _stale_xmp(photo: Tags) -> bool:
    then, today = photo.get("Photoshop:IPTCDigest"), photo.get("File:CurrentIPTCDigest")
    return bool(then and today and then != today)


def original_in(files: Sequence[Tags]) -> str | None:
    """The original fingerprint a photo carries, once a program has changed it."""
    for file in files:
        value = str(file.get("XMP-qmorig:OriginalSHA256") or "").strip().lower()
        if len(value) == 64 and set(value) <= set("0123456789abcdef"):
            return value
    return None


MADE_FROM = re.compile(r"from (\w+) to jpg")


def converted_from(photo: Tags) -> str | None:
    """What a JPEG was made from, if qfoto made it: its history says so (`convert.history`)."""
    for one in _listed(photo.get("XMP-xmpMM:History")):
        if isinstance(one, Mapping) and one.get("Action") == "converted":
            made = MADE_FROM.fullmatch(str(one.get("Parameters")))
            if made and one.get("SoftwareAgent") == "qfoto":
                return made[1]
    return None


# What a phone writes into a Live Photo, and the same into its clip.
LIVE_PHOTO = ("Apple:ContentIdentifier", "Apple:MediaGroupUUID", "Keys:ContentIdentifier")


def live_photo_mark(file: Tags) -> str | None:
    """The mark that ties a Live Photo to its clip; None in any other photo or video."""
    found = (str(file.get(tag) or "").strip() for tag in LIVE_PHOTO)
    return next((mark for mark in found if mark), None)


def seconds_of(video: Tags) -> float | None:
    """How long a video lasts, as far as it says."""
    try:
        seconds = float(video.get("QuickTime:Duration") or 0)
    except ValueError:
        return None
    return seconds if 0 < seconds < float("inf") else None


@dataclass(frozen=True)
class Taken:
    """A photo's date, and the tags its parts came from."""

    date: Date
    tag: str
    offset_tag: str | None
    sidecar: bool


def date_taken(
    files: Sequence[Tags], kind: str, zone: str, writable: bool = True
) -> Iterator[Taken]:
    """The dates a photo or video gives, in the Schema's order (6.2): the first is the one it is
    filed by. `files` is the photo itself, then its sidecars."""
    table = {one["date"]: one for one in sources()["video_dates" if kind == "video" else "dates"]}
    order = files if not _stale_xmp(files[0]) else [Tags(_without_digest(files[0])), *files[1:]]
    for file, tag in ranked(list(table), order, writable):
        source = table[tag]
        date = _date_from(file, source, zone)
        if date is not None:
            offset = source.get("time") or source.get("offset") or tag
            yield Taken(date, tag, offset if date.offset else None, file.sidecar)


def _without_digest(photo: Tags) -> dict[str, Any]:
    """The date's order is its own (EXIF, IPTC, XMP), whichever of the last two is the newer."""
    return {tag: value for tag, value in photo.read.items() if tag != "Photoshop:IPTCDigest"}


def _date_from(file: Tags, source: Mapping[str, Any], zone: str) -> Date | None:
    raw = file.get(source["date"])
    if "time" in source:
        return dates.parse_iptc(raw, file.get(source["time"]))
    date = dates.parse(raw)
    if date is None or source["date"] == CLOCK and date.year <= CLOCK_BEGINS:
        return None
    if source.get("utc") and date.hour is not None:
        own = dates.read_offset(file.get(source["zone"]))
        return dates.in_zone(date, zone) if own is None else dates.at_offset(date, own)
    if date.second is not None and date.fraction is None:
        date = replace(date, fraction=dates.read_fraction(file.get(source.get("fraction", ":"))))
    if date.hour is not None and date.offset is None:
        date = replace(date, offset=dates.read_offset(file.get(source.get("offset", ":"))))
    return date


def settled_date(found: list[Taken]) -> Taken | None:
    """The date a photo is filed by: the first, with a fraction and an offset borrowed from another
    that says the same second, where it has none itself (Schema, 6.2)."""
    if not found:
        return None
    first = found[0]
    date = first.date
    same = [one for one in found[1:] if one.date.whole == date.whole and date.second is not None]
    if date.fraction is None:
        lent = next((one.date.fraction for one in same if one.date.fraction is not None), None)
        date = replace(date, fraction=lent)
    offset_tag = first.offset_tag
    if _doubtful(first) and not any(one.date.offset == "+00:00" for one in same):
        date, offset_tag = replace(date, offset=None), None  # cameras often write it by default
    if date.offset is None:
        for one in same:
            if one.date.offset and not _doubtful(one):
                date, offset_tag = replace(date, offset=one.date.offset), one.offset_tag
                break
    return Taken(date, first.tag, offset_tag, first.sidecar)


def _doubtful(one: Taken) -> bool:
    return one.tag.startswith("IPTC:") and one.date.offset == "+00:00"


# --- everything else ---


@dataclass(frozen=True)
class Source:
    """Where a value came from."""

    tag: str
    sidecar: bool = False


@dataclass
class Reading:
    """What a photo says, ready for the database."""

    values: dict[str, Any] = field(default_factory=dict)
    sources: dict[str, Source] = field(default_factory=dict)
    conflicts: list[tuple[str, Source, str]] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    tags: list[Nested] = field(default_factory=list)
    people: list[tuple[str, str]] = field(default_factory=list)  # and where they are named
    regions: list[Region] = field(default_factory=list)  # as the file has them
    original: str | None = None
    converted_from: str | None = None  # what qfoto made the file from: `heic`
    date: Date | None = None
    live_photo_mark: str | None = None
    seconds: float | None = None  # of a video
    error: str | None = None
    unreadable: bool = False

    def lose(self, column: str, source: Source, value: Any) -> None:
        if not any(one[:2] == (column, source) for one in self.conflicts):
            self.conflicts.append((column, source, _as_text(value)))


def read(files: Sequence[Tags], kind: str, zone: str, extension: str) -> Reading:
    """Read one photo: `files` is what the photo itself says, then what its sidecars say."""
    result = Reading(original=original_in(files), converted_from=converted_from(files[0]))
    if "Error" in files[0].read:
        result.error = str(files[0].read["Error"])
        result.unreadable = True
    writable = extension.lower().lstrip(".") in sources()["writable"]
    _read_date(result, files, kind, zone, writable)
    for column, how in sources()["columns"].items():
        if how["type"] in READERS:
            _read_value(result, column, how, files, writable)
    _read_size(result, files[0], kind)
    _read_many(result, files)
    result.live_photo_mark = live_photo_mark(files[0])
    result.seconds = seconds_of(files[0]) if kind == "video" else None
    return result


def _read_date(
    result: Reading, files: Sequence[Tags], kind: str, zone: str, writable: bool
) -> None:
    found = list(date_taken(files, kind, zone, writable))
    taken = settled_date(found)
    if taken is None:
        return
    date = result.date = taken.date
    result.values["cx_date_taken"] = date.text
    result.values["cx_date_taken_precision"] = date.precision
    for column in ("cx_date_taken", "cx_date_taken_precision"):
        result.sources[column] = Source(taken.tag, taken.sidecar)
    if date.offset:
        result.values["cx_date_taken_utc_offset"] = date.offset
        lender = next((one for one in found if one.offset_tag == taken.offset_tag), taken)
        result.sources["cx_date_taken_utc_offset"] = Source(str(taken.offset_tag), lender.sidecar)
    for one in found[1:]:
        shorter, longer = sorted((one.date.whole, date.whole), key=len)
        if not longer.startswith(shorter) or (
            one.date.fraction and date.fraction and one.date.fraction != date.fraction
        ):
            result.lose("cx_date_taken", Source(one.tag, one.sidecar), one.date.text)
        elif one.date.offset and date.offset and one.date.offset != date.offset:
            if not _doubtful(one):
                source = Source(str(one.offset_tag), one.sidecar)
                result.lose("cx_date_taken_utc_offset", source, one.date.offset)


def _read_size(result: Reading, photo: Tags, kind: str) -> None:
    """The size of the picture as it is seen, turned upright."""
    tag = sources()["columns"]["cx_width"]["sources"][0]
    parts = re.findall(r"\d+", str(photo.get(tag) or ""))
    if len(parts) != 2 or not int(parts[0]) or not int(parts[1]):
        return
    size = (int(parts[0]), int(parts[1]))
    if kind == "video":
        turned = str(photo.get("Composite:Rotation") or "0") in ("90", "270")
    else:
        turned = result.values.get("cx_orientation", 1) >= 5
    result.values["cx_width"], result.values["cx_height"] = size[::-1] if turned else size
    result.sources["cx_width"] = result.sources["cx_height"] = Source(tag)


def _read_value(
    result: Reading, column: str, how: Mapping[str, Any], files: Sequence[Tags], writable: bool
) -> None:
    """The first source that has a value wins; others that differ are kept beside it."""
    reader = READERS[how["type"]]
    for file, tag in ranked(how["sources"], files, writable):
        value = reader(file, tag, column)
        if value is None:
            continue
        source = Source(tag, file.sidecar)
        if column not in result.values:
            result.values[column] = value
            result.sources[column] = source
        elif not _same(how["type"], value, result.values[column]):
            result.lose(column, source, value)


def _text(file: Tags, tag: str, column: str) -> str | None:
    value = file.get(tag)
    text = clean(value[0] if isinstance(value, list) else value) if value is not None else ""
    if column == "cx_caption" and text.upper() in sources()["boilerplate"]:
        return None
    return text or None


def _code(file: Tags, tag: str, column: str) -> str | None:
    text = _text(file, tag, column)
    return text and text.upper()


def _version(file: Tags, tag: str, column: str) -> str | None:
    text = _text(file, tag, column)
    return text and ".".join(re.split(r"[ .]+", text))


def _number(file: Tags, tag: str, column: str) -> float | None:
    """A number above zero: apertures and exposures have no others."""
    text = _text(file, tag, column)
    try:
        value = float((text or "").split()[0])
    except (IndexError, ValueError):
        return None
    return value if 0 < value < float("inf") else None


def _whole(file: Tags, tag: str, column: str) -> int | None:
    value = _number(file, tag, column)
    return round(value) if value and round(value) else None


def _orientation(file: Tags, tag: str, column: str) -> int | None:
    value = _whole(file, tag, column)
    return value if value in range(1, 9) else None


def _position(file: Tags, tag: str, column: str) -> float | None:
    """One half of a position. Both come from the same source, or neither does."""
    pair = position(file, tag)
    return pair and pair[0 if column == "cx_latitude" else 1]


def position(file: Tags, tag: str) -> tuple[float, float] | None:
    """The latitude and longitude of a source; None when it has none, or says 0, 0."""
    group = tag.split(":")[0]
    if tag.endswith("GPSCoordinates"):
        parts = str(file.get(tag) or "").split()
        found = [_degrees(one, None, 180) for one in parts[:2]]
    else:
        found = [
            _degrees(file.get(f"{group}:{name}"), file.get(f"{group}:{name}Ref"), most)
            for name, most in (("GPSLatitude", 90), ("GPSLongitude", 180))
        ]
    if len(found) != 2 or found[0] is None or found[1] is None or abs(found[0]) > 90:
        return None
    return None if found == [0, 0] else (found[0], found[1])


DEGREES = re.compile(r"(-?[\d.]+)(?:,([\d.]+))?(?:,([\d.]+))? ?([NSEW])?")


def _degrees(value: Any, ref: Any, most: float) -> float | None:
    """`38,43.338N`, or `-9.1393`, or `9.1393` with a separate `W`."""
    found = DEGREES.fullmatch(clean(value if value is not None else ""))
    if not found:
        return None
    try:
        parts = [float(found[n] or 0) for n in (1, 2, 3)]
    except ValueError:
        return None
    degrees = abs(parts[0]) + parts[1] / 60 + parts[2] / 3600
    side = found[4] or clean(ref or "")[:1].upper()
    if side in ("S", "W") or (side == "" and found[1].startswith("-")):
        degrees = -degrees
    return round(degrees, 8) + 0.0 if abs(degrees) <= most else None


def _altitude(file: Tags, tag: str, column: str) -> float | None:
    if tag.endswith("GPSCoordinates"):
        parts = str(file.get(tag) or "").split()
        value, below = parts[2] if len(parts) > 2 else None, False
    else:
        value = file.get(tag)
        below = str(file.get(f"{tag}Ref") or "0").strip() == "1"
    try:
        metres = float(value) if value is not None else None
    except (TypeError, ValueError):
        return None
    if metres is None or not abs(metres) < 1e6:
        return None
    return -abs(metres) + 0.0 if below else metres


READERS: dict[str, Callable[[Tags, str, str], Any]] = {
    "text": _text, "code": _code, "version": _version, "number": _number, "whole": _whole,
    "orientation": _orientation, "position": _position, "altitude": _altitude,
}  # fmt: skip


def _same(how: str, one: Any, other: Any) -> bool:
    """Whether two sources say the same: numbers are often rounded on their way."""
    if how in CLOSE:
        relative, absolute = CLOSE[how]
        return math.isclose(one, other, rel_tol=relative, abs_tol=absolute)
    return bool(one == other)


# How far apart two numbers may be and still say the same: a part of them, and an amount.
CLOSE = {"number": (0.001, 0.0), "position": (0.0, 0.00001), "altitude": (0.0, 0.01)}


def _as_text(value: Any) -> str:
    if isinstance(value, float):
        return repr(int(value)) if value.is_integer() else repr(value)
    return str(value)


def _read_many(result: Reading, files: Sequence[Tags]) -> None:
    """Keywords, nested tags, people and regions: what every source says, together."""
    many = sources()["many"]
    words = (clean(one) for tag in many["cx_keyword"] for f in files for one in _listed(f.get(tag)))
    result.keywords = [one for one in dict.fromkeys(words) if one]
    for scheme, (tag, separator) in many["cx_tag"].items():
        for file in files:
            found = nested.read(file.get(tag), scheme, separator)
            if scheme == "iptc_catalog_sets":
                own = nested.read(file.get(many["cx_tag"]["media_pro"][0]), "media_pro", "|")
                if own:  # the XMP copy is the one that counts
                    if {one.path for one in found} - {one.path for one in own}:
                        written = "; ".join(one.as_written for one in found)
                        result.lose("cx_tag", Source(tag, file.sidecar), written)
                    continue
            result.tags += [one for one in found if one not in result.tags]
    for file in files:
        if not result.regions:
            _read_regions(result, file, many["cx_face_region"])
    people = [
        (clean(name), where)
        for where, tag in many["cx_person"].items()
        for file in files
        for name in _listed(file.get(tag))
    ]
    people += [
        (one.name, "face_region") for one in result.regions if one.name and one.kind == "face"
    ]
    result.people = [one for one in dict.fromkeys(people) if one[0]]


def _read_regions(result: Reading, file: Tags, tags: Mapping[str, str]) -> None:
    found, wrong = regions.read_mwg(file.get(tags["mwg"]))
    others, also_wrong = regions.read_microsoft(file.get(tags["microsoft"]))
    if found:
        extra = [one for one in others if not any(regions.same(one, known) for known in found)]
        if extra:
            said = "; ".join(regions.described(one) for one in extra)
            result.lose("cx_face_region", Source(tags["microsoft"], file.sidecar), said)
    result.regions = found or others
    if wrong + also_wrong:
        said = "left out: " + ", ".join(dict.fromkeys(wrong + also_wrong))
        result.error = f"{result.error}; {said}" if result.error else said
