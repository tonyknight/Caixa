"""What a photo says about itself, in the database's columns (Schema, sections 5 to 7).

Which tag feeds which column, and in what order, is in `data/cx_value_sources.json`, not here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from functools import cache
from importlib import resources
from typing import Any, Iterator, Mapping

from qfoto import dates
from qfoto.dates import Date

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
        return None


def original_in(files: list[Tags]) -> str | None:
    """The original fingerprint a photo carries, once a program has changed it."""
    for file in files:
        value = str(file.get("XMP-qmorig:OriginalSHA256") or "").strip().lower()
        if len(value) == 64 and set(value) <= set("0123456789abcdef"):
            return value
    return None


@dataclass(frozen=True)
class Taken:
    """A photo's date, and the tags its parts came from."""

    date: Date
    tag: str
    offset_tag: str | None
    sidecar: bool


def date_taken(files: list[Tags], kind: str, zone: str) -> Iterator[Taken]:
    """The dates a photo or video gives, in the Schema's order (6.2): the first is the one it is
    filed by. `files` is the photo itself, then its sidecars."""
    table = sources()["video_dates" if kind == "video" else "dates"]
    for file in files:
        for source in table:
            date = _date_from(file, source, zone)
            if date is not None:
                offset = source.get("offset") if source.get("offset") else source["date"]
                if source.get("time"):
                    offset = source["time"]
                yield Taken(date, source["date"], offset if date.offset else None, file.sidecar)


def _date_from(file: Tags, source: Mapping[str, Any], zone: str) -> Date | None:
    raw = file.get(source["date"])
    if "time" in source:
        return dates.parse_iptc(raw, file.get(source["time"]))
    date = dates.parse(raw)
    if date is None:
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
