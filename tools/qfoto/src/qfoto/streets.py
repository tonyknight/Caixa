"""Street maps of where the photos were taken (D29).

They are cut from Protomaps' build of OpenStreetMap, which is made each day and kept for a week: only
the squares around photos that have a position. Each becomes a script of its own in `.qfoto/map-cache/`,
in the form of the built-in map (`world.py`), so that the page draws it from the folder with no
network; `streets.js` there says which squares there are. The map's server can tell from the squares
that are asked for roughly where photos were taken, so nothing is asked for until the owner wants it.
"""

from __future__ import annotations

import gzip
import json
import math
import struct
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, NamedTuple

from qfoto import config
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool
from qfoto.files import write_text
from qfoto.library import Library
from qfoto.parallel import Workers
from qfoto.pmtiles import Archive, NotThere, Part, Place
from qfoto.world import cut, packed

FOLDER = "map-cache"
LIST = "streets.js"
VERSION = 1  # of what is in a square: when it changes, all are downloaded again
SERVER = "https://build.protomaps.com"
DAYS = 8  # how far back to look for a build
ZOOMS = (12, 14)  # what is kept: a town, and its streets with their names
AROUND = 1  # squares on each side of a photo's own that come too, also so that less is told
UNITS = 4096  # across a square
EDGE = 32  # units a shape goes beyond its square, so that no seam shows
TOGETHER = 1 << 17  # bytes between two squares that are not worth another request
MOST = 1 << 21  # bytes in one request

Progress = Callable[[int, int, str], None]


@dataclass
class Report:
    """What an update did."""

    places: int = 0  # squares there should be
    got: int = 0
    bytes: int = 0  # that they take on the disk
    made: str = ""  # the day of the map
    stopped: bool = False


# --- which squares ---


def wanted(library: Library) -> set[Place]:
    """The squares around every photo that has a position."""
    places: set[Place] = set()
    for latitude, longitude in library.database.execute(
        "SELECT DISTINCT round(cx_latitude, 4), round(cx_longitude, 4) FROM cx_photo"
        " WHERE cx_latitude IS NOT NULL AND trashed_at IS NULL AND missing_since IS NULL"
    ):
        places.update(around(latitude, longitude))
    return places


def around(latitude: float, longitude: float) -> Iterator[Place]:
    if abs(latitude) > 85:
        return  # (the map ends there)
    across = (longitude + 180) / 360
    down = (1 - math.asinh(math.tan(math.radians(latitude))) / math.pi) / 2
    for zoom in ZOOMS:
        many = 1 << zoom
        column, row = math.floor(across * many), math.floor(down * many)
        for x in range(column - AROUND, column + AROUND + 1):
            for y in range(row - AROUND, row + AROUND + 1):
                if 0 <= y < many:
                    yield zoom, x % many, y


# --- the cache ---


class _Cache:
    """`.qfoto/map-cache/`: the squares there are, and those that are known to be empty."""

    def __init__(self, library: Library) -> None:
        self.folder = library.folder / FOLDER
        self.made = ""
        self.there: set[Place] = set()
        self.empty: set[Place] = set()
        said = read_list(self.folder)
        if said:
            self.made = said["made"]
            self.there = {place for place in _places(said["squares"]) if self.file(place).exists()}
            self.empty = _places(said["empty"])

    def file(self, place: Place) -> Path:
        return self.folder / f"{name_of(place)}.js"

    def save(self) -> None:
        said = {
            "version": VERSION,
            "made": self.made,
            "squares": _listed(self.there),
            "empty": _listed(self.empty),
        }
        write_text(self.folder / LIST, _script("streets", said))

    def tidy(self) -> None:
        """Remove squares that are in no list."""
        for path in self.folder.glob("*-*-*.js"):
            try:
                zoom, x, y = map(int, path.stem.split("-"))
            except ValueError:
                continue
            if (zoom, x, y) not in self.there:
                path.unlink()


def read_list(folder: Path) -> dict[str, Any] | None:
    """What `streets.js` says; None when there is none, or it is of another form."""
    try:
        text = (folder / LIST).read_text("utf-8")
        said: dict[str, Any] = json.loads(text[text.index("{") : text.rindex("}") + 1])
        return said if said["version"] == VERSION else None
    except (OSError, ValueError, KeyError):
        return None


def mark(library: Library) -> str | None:
    """For the gallery: there are street maps, and which."""
    said = read_list(library.folder / FOLDER)
    if not said or not said["squares"]:
        return None
    return f"{said['made']}-{sum(len(some) for some in said['squares'].values())}"


def name_of(place: Place) -> str:
    return "-".join(map(str, place))


def _script(name: str, said: object) -> str:
    text = json.dumps(said, ensure_ascii=False, separators=(",", ":"))
    return f'qfoto.world("{name}",{text});\n'


def _listed(places: set[Place]) -> dict[str, list[str]]:
    listed: dict[str, list[str]] = defaultdict(list)
    for zoom, x, y in sorted(places):
        listed[str(zoom)].append(f"{x}-{y}")
    return listed


def _places(listed: dict[str, list[str]]) -> set[Place]:
    found = set()
    for zoom, places in listed.items():
        for place in places:
            x, y = place.split("-")
            found.add((int(zoom), int(x), int(y)))
    return found


# --- bringing them up to date ---


def want(library: Library, wanted: bool = True) -> None:
    """Remember whether this library is to have street maps."""
    if library.config.street_maps != wanted:
        library.config.street_maps = wanted
        config.write(library.folder / "library.yaml", library.config)


def update(
    library: Library,
    *,
    again: bool = False,
    source: str | None = None,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Report:
    """Download the squares that are not there yet; with `again` all of them, as the map is now, and
    remove those of places where no photo is any more."""
    cache = _Cache(library)
    places = wanted(library)
    report = Report(len(places), made=cache.made)
    missing = places if again else places - cache.there - cache.empty
    if missing:
        total = len(missing)
        if progress is not None:
            progress(0, total, "")
        archive, made = _open(source)
        with Workers(workers) as pool:
            found = archive.find(missing, pool.in_order)
            report.made = cache.made = made
            cache.empty = (cache.empty | (missing - found.keys())) - found.keys()
            done = total - len(found)
            pool.expect(len(found))

            def get(job: list[tuple[Place, Part]]) -> list[tuple[Place, str | None]]:
                first = job[0][1].first
                data = archive.read(first, max(p.first + p.length for _, p in job) - first)
                tiles = [
                    (place, data[part.first - first : part.first - first + part.length])
                    for place, part in job
                ]
                return pool.do(_squares, tiles, archive.packed)

            try:
                for squares in pool.in_order(get, list(_together(found)), cancelled):
                    for place, text in squares:
                        if text is None:
                            cache.empty.add(place)
                            continue
                        write_text(cache.file(place), text)
                        cache.there.add(place)
                        report.got += 1
                    done += len(squares)
                    if progress is not None:
                        progress(done, total, "")
            finally:
                cache.save()
        report.stopped = done < total
    if again and not report.stopped:
        cache.there &= places
        cache.empty &= places
        cache.save()
        cache.tidy()
    report.bytes = sum(cache.file(place).stat().st_size for place in cache.there)
    return report


def _open(source: str | None) -> tuple[Archive, str]:
    """The map to cut from, and its day: the newest there is, unless said."""
    if source:
        try:
            return Archive(source), date.today().isoformat()
        except OSError as error:
            raise QfotoError(f"{source} cannot be read: {error.strerror}") from error
    today = datetime.now(timezone.utc).date()
    for back in range(DAYS):
        day = today - timedelta(days=back)
        try:
            return Archive(f"{SERVER}/{day:%Y%m%d}.pmtiles"), day.isoformat()
        except NotThere:
            continue
    raise QfotoError(f"No map from the last {DAYS} days was found at {SERVER}.")


def _together(found: dict[Place, Part]) -> Iterator[list[tuple[Place, Part]]]:
    """The squares in the order the archive has them; those that are near in one request."""
    job: list[tuple[Place, Part]] = []
    first = end = 0
    for place, part in sorted(found.items(), key=lambda one: one[1]):
        far = part.first > end + TOGETHER or part.first + part.length > first + MOST
        if job and (far or len(job) >= 16):
            yield job
            job = []
        if not job:
            first = part.first
        job.append((place, part))
        end = max(end, part.first + part.length) if len(job) > 1 else part.first + part.length
    if job:
        yield job


def said(report: Report) -> str:
    """How it went, in a line."""
    if not report.places:
        return "No photo here says where it was taken, so there are no street maps to get."
    size = f"{max(1, round(report.bytes / 1e6)):,} MB"
    if report.stopped:
        return "Stopped before all the street maps were downloaded. Run it again to get the rest."
    if not report.got:
        return f"The street maps are all there ({size})."
    return f"Street maps of where the photos were taken: {report.got:,} new pieces, {size} in all."


# --- from a tile of the archive to a square of qfoto's map ---


class Feature(NamedTuple):
    kind: int  # 1 points, 2 lines, 3 areas
    tags: dict[str, Any]
    lines: list[list[tuple[int, int]]]


def _numbers(data: bytes) -> list[int]:
    values = []
    value = shift = 0
    for byte in data:
        value |= (byte & 127) << shift
        if byte < 128:
            values.append(value)
            value = shift = 0
        else:
            shift += 7
    return values


def _fields(data: bytes) -> Iterator[tuple[int, Any]]:
    """The fields of a protocol buffer: whole numbers as they are, the rest as bytes."""
    at, end = 0, len(data)

    def take() -> int:
        nonlocal at
        value = shift = 0
        while True:
            byte = data[at]
            at += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value
            shift += 7

    while at < end:
        key = take()
        kind = key & 7
        if kind == 0:
            yield key >> 3, take()
            continue
        length = take() if kind == 2 else 8 if kind == 1 else 4
        yield key >> 3, data[at : at + length]
        at += length


def _value(data: bytes) -> Any:
    for field, value in _fields(data):
        if field == 1:
            return value.decode("utf-8", "replace")
        if field in (2, 3):
            return struct.unpack("<f" if field == 2 else "<d", value)[0]
        if field == 6:
            return (value >> 1) ^ -(value & 1)
        return bool(value) if field == 7 else value
    return None


def layers_of(data: bytes) -> dict[str, list[Feature]]:
    """What a vector tile holds (Mapbox's form, version 2), in units of 4096 across."""
    found: dict[str, list[Feature]] = {}
    for field, layer in _fields(data):
        if field != 3:
            continue
        name, wide, keys, values, features = "", UNITS, [], [], []
        for part, value in _fields(layer):
            if part == 1:
                name = value.decode()
            elif part == 2:
                features.append(value)
            elif part == 3:
                keys.append(value.decode())
            elif part == 4:
                values.append(_value(value))
            elif part == 5:
                wide = value
        if name in LAYERS:
            found[name] = [_feature(one, keys, values, UNITS / wide) for one in features]
    return found


def _feature(data: bytes, keys: list[str], values: list[Any], scale: float) -> Feature:
    kind, tags, drawn = 0, {}, b""
    for field, value in _fields(data):
        if field == 2:
            said = _numbers(value)
            # (archives of before 2024 have `pmap:kind` for `kind`)
            tags = {keys[a].removeprefix("pmap:"): values[b] for a, b in zip(said[::2], said[1::2])}
        elif field == 3:
            kind = value
        elif field == 4:
            drawn = value
    lines: list[list[tuple[int, int]]] = []
    numbers = iter(_numbers(drawn))
    x = y = 0
    for command in numbers:
        what, many = command & 7, command >> 3
        if what == 7:
            continue
        for _ in range(many):
            right, below = next(numbers), next(numbers)
            x += (right >> 1) ^ -(right & 1)
            y += (below >> 1) ^ -(below & 1)
            point = (x, y) if scale == 1 else (round(x * scale), round(y * scale))
            if what == 1:
                lines.append([point])
            else:
                lines[-1].append(point)
    return Feature(kind, tags, lines)


LAYERS = ("earth", "landuse", "water", "buildings", "roads", "places")
GREEN = {
    "park", "forest", "wood", "grass", "garden", "meadow", "scrub", "nature_reserve", "national_park",
    "protected_area", "golf_course", "recreation_ground", "cemetery", "orchard", "pitch", "playground",
    "wetland", "zoo", "village_green", "allotments", "dog_park", "grassland",
}  # fmt: skip
SAND = {"beach", "sand"}
ROADS = {"highway": "highway", "major_road": "major", "minor_road": "minor", "path": "path"}


def _layer_of(name: str, feature: Feature) -> str | None:
    """Which layer of qfoto's own map this belongs to; None when it is not drawn."""
    kind, tags = feature.tags.get("kind"), feature.tags
    if name == "roads":
        if (
            feature.kind != 2
            or kind == "path"
            and tags.get("kind_detail") in ("sidewalk", "crossing")
        ):
            return None
        if kind == "rail":
            return None if tags.get("is_tunnel") or tags.get("service") else "rail"
        return ROADS.get(str(kind))
    if name == "water":
        return {2: "stream", 3: "water"}.get(feature.kind)
    if feature.kind != 3:
        return None
    if name == "landuse":
        return "green" if kind in GREEN else "sand" if kind in SAND else None
    return {"earth": "earth", "buildings": "building"}.get(name)


def square(data: bytes) -> dict[str, Any] | None:
    """A tile as the page draws it: its layers, each packed as the built-in map's are, and the names
    of its streets and places. None when there is nothing but sea."""
    shapes: dict[str, list[list[tuple[int, int]]]] = defaultdict(list)
    streets: list[list[Any]] = []
    places: list[list[Any]] = []
    for name, features in layers_of(data).items():
        for feature in features:
            if name == "places":
                places += _place(feature)
                continue
            layer = _layer_of(name, feature)
            if layer is None:
                continue
            for line in feature.lines:
                shapes[layer] += _clipped(line, feature.kind == 3)
            if name == "roads" and layer != "rail" and feature.tags.get("name"):
                streets += _street(feature, layer)
    if not set(shapes) - {"water"}:
        return None
    made: dict[str, Any] = {layer: packed(lines) for layer, lines in shapes.items() if lines}
    if streets:
        made["streets"] = _best(streets)
    if places:
        made["places"] = sorted(places, key=lambda one: (-one[2], one[3]))
    return made


def _clipped(line: list[tuple[int, int]], filled: bool) -> list[list[tuple[int, int]]]:
    least, most = -EDGE, UNITS + EDGE
    if all(least <= x <= most and least <= y <= most for x, y in line):
        return [line] if len(line) > (2 if filled else 1) else []
    pieces: list[Any] = [line]
    for axis in (0, 1):
        for at, above in ((least, True), (most, False)):
            pieces = [part for one in pieces for part in cut(one, axis, at, above, filled)]
    whole = []
    for piece in pieces:
        points = [(round(x), round(y)) for x, y in piece]
        if filled and len(points) > 1 and points[0] == points[-1]:
            points.pop()
        if len(points) > (2 if filled else 1):
            whole.append(points)
    return whole


def _place(feature: Feature) -> Iterator[list[Any]]:
    """A town or a part of one: where, how much it matters, and its name."""
    name, kind = feature.tags.get("name"), feature.tags.get("kind")
    if not name or kind not in ("locality", "macrohood", "neighbourhood"):
        return
    rank = int(feature.tags.get("population_rank") or 0) + (0 if kind == "neighbourhood" else 2)
    if kind == "locality":
        rank += 20 if feature.tags.get("kind_detail") in ("city", "town", "village") else 5
    for [(x, y), *_] in feature.lines:
        if 0 <= x < UNITS and 0 <= y < UNITS:  # (each only in its own square)
            yield [x, y, rank, name]


STRAIGHT = math.radians(14)  # how much a street may turn under its name
RANKS = {"highway": 3, "major": 2, "minor": 1, "path": 0}


def _street(feature: Feature, layer: str) -> Iterator[list[Any]]:
    """Where a street's name can stand: the middle of its longest straight part, its direction there
    in degrees, and how long that part is."""
    best: tuple[float, tuple[int, int], tuple[int, int]] | None = None
    for line in feature.lines:
        begin, way = 0, None
        for k in range(1, len(line)):
            (a, b), (c, d) = line[k - 1], line[k]
            if (a, b) == (c, d):
                continue
            here = math.atan2(d - b, c - a)
            if way is None or abs((here - way + math.pi) % (2 * math.pi) - math.pi) > STRAIGHT:
                begin, way = k - 1, here
            long = math.dist(line[begin], line[k])
            if best is None or long > best[0]:
                best = (long, line[begin], line[k])
    if best is None or best[0] < 200:  # (too short for any name, however close)
        return
    long, (a, b), (c, d) = best
    x, y = (a + c) // 2, (b + d) // 2
    turn = round(math.degrees(math.atan2(d - b, c - a)))
    turn = turn - 180 if turn > 90 else turn + 180 if turn <= -90 else turn  # never upside down
    if 0 <= x < UNITS and 0 <= y < UNITS:
        yield [x, y, turn, round(long), RANKS[layer], feature.tags["name"]]


def _best(streets: list[list[Any]]) -> list[list[Any]]:
    """The larger and longer streets first, and the same name not twice close together."""
    kept: list[list[Any]] = []
    where: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for one in sorted(streets, key=lambda one: (-one[4], -one[3], one[5], one[0], one[1])):
        if all(math.dist(one[:2], other) > 1500 for other in where[one[5]]):
            where[one[5]].append((one[0], one[1]))
            kept.append(one)
    return kept


# --- in the workers' processes ---


def _squares(
    tiles: Iterable[tuple[Place, bytes]], zipped: bool, tool: Exiftool
) -> list[tuple[Place, str | None]]:
    done = []
    for place, data in tiles:
        made = square(gzip.decompress(data) if zipped else data)
        done.append((place, _script(name_of(place), made) if made else None))
    return done
