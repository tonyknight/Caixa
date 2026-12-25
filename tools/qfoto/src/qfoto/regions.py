"""Rectangles marked in a photo, such as faces.

They are places on the photo as it is seen, once a viewer has turned it by its EXIF orientation. That is
how the programs write them whose photos qfoto was made for (D25), so nothing has to turn with it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any, Mapping


@dataclass(frozen=True)
class Region:
    """A rectangle as parts of the picture's width and height, from its top left."""

    left: float
    top: float
    width: float
    height: float
    kind: str = "face"
    name: str | None = None
    applied: tuple[int, int] | None = None  # the size of the picture it was drawn on
    scheme: str = "mwg"


KINDS = {"face": "face", "pet": "pet", "focus": "focus", "barcode": "barcode"}


def read_mwg(info: Any) -> tuple[list[Region], list[str]]:
    """The regions of `XMP-mwg-rs:RegionInfo`, and what was wrong with those left out."""
    found: list[Region] = []
    wrong: list[str] = []
    if not isinstance(info, Mapping):
        return found, wrong
    on = info.get("AppliedToDimensions")
    applied = None
    if isinstance(on, Mapping):
        if str(on.get("Unit", "pixel")).lower() == "pixel":
            applied = _size(on.get("W"), on.get("H"))
        else:
            return found, [f"regions measured in {on.get('Unit')}"]
    for one in _listed(info.get("RegionList")):
        area = one.get("Area") if isinstance(one, Mapping) else None
        if not isinstance(area, Mapping):
            continue
        unit = str(area.get("Unit", "normalized")).lower()
        if unit != "normalized":
            wrong.append(f"a region measured in {unit}")
            continue
        try:
            x, y = float(area["X"]), float(area["Y"])
            w, h = float(area.get("W", area.get("D", 0))), float(area.get("H", area.get("D", 0)))
        except (KeyError, TypeError, ValueError):
            wrong.append("a region without a place")
            continue
        region = _clamped(x - w / 2, y - h / 2, w, h)
        if region is None:
            wrong.append("an empty region")
            continue
        kind = KINDS.get(str(one.get("Type", "face")).lower(), "other")
        found.append(replace(region, kind=kind, name=_name(one.get("Name")), applied=applied))
    return found, wrong


def read_microsoft(info: Any) -> tuple[list[Region], list[str]]:
    """The regions of `XMP-MP:RegionInfoMP`."""
    found: list[Region] = []
    wrong: list[str] = []
    for one in _listed(info.get("Regions")) if isinstance(info, Mapping) else []:
        if not isinstance(one, Mapping) or not one.get("Rectangle"):
            continue  # (a name with no place)
        parts = re.findall(r"-?\d+(?:\.\d+)?(?:[eE]-?\d+)?", str(one["Rectangle"]))
        region = _clamped(*map(float, parts)) if len(parts) == 4 else None
        if region is None:
            wrong.append("an empty region")
            continue
        found.append(replace(region, name=_name(one.get("PersonDisplayName")), scheme="microsoft"))
    return found, wrong


def _clamped(left: float, top: float, width: float, height: float) -> Region | None:
    x, y = min(1.0, max(0.0, left)), min(1.0, max(0.0, top))
    w, h = min(1.0, left + width) - x, min(1.0, top + height) - y
    return Region(x, y, w, h) if w > 0 and h > 0 and width > 0 and height > 0 else None


def _size(w: Any, h: Any) -> tuple[int, int] | None:
    try:
        size = round(float(w)), round(float(h))
    except (TypeError, ValueError):
        return None
    return size if min(size) > 0 else None


def _listed(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [] if value is None else [value]


def _name(value: Any) -> str | None:
    return str(value).strip() or None if value is not None else None


def same(one: Region, other: Region) -> bool:
    """Whether two programs marked the same place, and gave it no other name."""
    sides = ("left", "top", "width", "height")
    near = all(abs(getattr(one, side) - getattr(other, side)) <= 0.01 for side in sides)
    return near and one.name in (None, other.name)


def described(one: Region) -> str:
    place = ", ".join(f"{v:.4g}" for v in (one.left, one.top, one.width, one.height))
    return f"{one.name}: {place}" if one.name else place
