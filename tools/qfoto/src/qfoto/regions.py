"""Rectangles marked in a photo, such as faces, and how they turn with it.

Programs write them for the picture as it is stored. A viewer then turns the picture by its EXIF
orientation, and the rectangle has to turn with it.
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


def upright(region: Region, orientation: int, stored: tuple[int, int] | None = None) -> Region:
    """Where a region is once the picture is turned upright.

    Some programs write regions for the upright picture instead. The size they say it was drawn on
    tells, when the picture is turned on its side: then the region is right already.
    """
    if orientation not in range(2, 9):
        return region
    if orientation >= 5 and region.applied and stored:
        wide, applied_wide = stored[0] > stored[1], region.applied[0] > region.applied[1]
        if (
            stored[0] != stored[1]
            and region.applied[0] != region.applied[1]
            and wide != applied_wide
        ):
            return region
    x, y, w, h = region.left, region.top, region.width, region.height
    right, below = 1 - x - w, 1 - y - h
    left, top = {
        2: (right, y), 3: (right, below), 4: (x, below), 5: (y, x),
        6: (below, x), 7: (below, right), 8: (y, right),
    }[orientation]  # fmt: skip
    if orientation >= 5:
        w, h = h, w
    applied = region.applied
    if applied and orientation >= 5:
        applied = (applied[1], applied[0])
    return replace(region, left=left, top=top, width=w, height=h, applied=applied)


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


# --- turning what a file says ---


def turned_mwg(info: Any, orientation: int, stored: tuple[int, int]) -> Any:
    """`RegionInfo` for the upright picture, everything else in it kept."""
    if not isinstance(info, Mapping):
        return info
    on = info.get("AppliedToDimensions")
    applied = _size(on.get("W"), on.get("H")) if isinstance(on, Mapping) else None
    regions = []
    turned = False
    for one in _listed(info.get("RegionList")):
        area = one.get("Area") if isinstance(one, Mapping) else None
        try:
            assert isinstance(area, Mapping)
            w, h = float(area["W"]), float(area["H"])
            x, y = float(area["X"]) - w / 2, float(area["Y"]) - h / 2
        except (AssertionError, KeyError, TypeError, ValueError):
            regions.append(one)
            continue
        was = Region(x, y, w, h, applied=applied)
        now = upright(was, orientation, stored)
        turned = turned or now is not was
        place = {
            "X": now.left + now.width / 2,
            "Y": now.top + now.height / 2,
            "W": now.width,
            "H": now.height,
        }
        regions.append({**one, "Area": {**area, **{k: round(v, 6) for k, v in place.items()}}})
    result = {**info, "RegionList": regions}
    if turned and orientation >= 5 and applied and isinstance(on, Mapping):
        result["AppliedToDimensions"] = {**on, "W": applied[1], "H": applied[0]}
    return result


def turned_microsoft(info: Any, orientation: int, stored: tuple[int, int]) -> Any:
    """`RegionInfoMP` for the upright picture."""
    if not isinstance(info, Mapping):
        return info
    regions = []
    for one in _listed(info.get("Regions")):
        read, _ = read_microsoft({"Regions": [one]})
        if read:
            now = upright(read[0], orientation, stored)
            place = ", ".join(f"{v:.6f}" for v in (now.left, now.top, now.width, now.height))
            one = {**one, "Rectangle": place}
        regions.append(one)
    return {**info, "Regions": regions}
