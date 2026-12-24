"""The gallery's map of the world, made from Natural Earth (naturalearthdata.com), which is in the
public domain. The map comes with qfoto; this is only needed to make it anew:

    python -m qfoto.world <a folder for Natural Earth's files>

Files that are not in the folder yet are fetched from Natural Earth's own server. The map is a
number of scripts, as a page opened from a folder may load nothing else: `world.js` for the whole
world, `1-*.js` for regions, `2-*.js` for the closest view, and `names.js`. The map is cut into small
squares, so that little is drawn at a time, with several in a file. Shapes are in whole numbers
across a square, each point as its distance from the one before, packed into letters. The page's
`chart.js` reads them.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
import urllib.request
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Iterator

SERVER = "https://naturalearth.s3.amazonaws.com"
TO = Path(__file__).parent / "gallery" / "world"

Point = tuple[float, float]  # from 0 to 1, across and down
Shape = list[Point]
Row = dict[str, str]
Wanted = Callable[[Row], bool]


@dataclass(frozen=True)
class Layer:
    """One kind of thing on the map, and what it is made of."""

    name: str
    file: str
    filled: bool = False
    wanted: Wanted = lambda row: True


@dataclass(frozen=True)
class Level:
    """How the map is cut: `across` squares each way, each `units` wide, shapes true to `within`. A
    file has `together` squares each way."""

    number: int
    across: int
    together: int
    units: int
    within: float  # units
    layers: tuple[Layer, ...]


def rank(most: int) -> Wanted:
    return lambda row: 0 <= number(row.get("scalerank", "")) <= most


def number(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        return -1.0  # (some fields are blank, or all asterisks)


def settled(row: Row) -> bool:
    return row["featurecla"].startswith("International")


def unsettled(row: Row) -> bool:
    return not settled(row) and row["featurecla"].split(" ")[0] not in ("Overlay", "Lease")


def highway(row: Row) -> bool:
    big = row["type"] in ("Major Highway", "Beltway", "Bypass") or row["expressway"] == "1"
    return big and row["featurecla"] == "Road"


def road(row: Row) -> bool:
    return not highway(row) and row["featurecla"] == "Road" and number(row["scalerank"]) <= 7


LAND, WATER, LINES = "10m_physical/ne_10m_", "50m_physical/ne_50m_", "10m_cultural/ne_10m_"
LEVELS = (
    Level(0, 1, 1, 16384, 1.0, (
        Layer("land", WATER + "land", True),
        Layer("lakes", WATER + "lakes", True, rank(3)),
        Layer("rivers", WATER + "rivers_lake_centerlines", wanted=rank(4)),
        Layer("borders", "50m_cultural/ne_50m_admin_0_boundary_lines_land", wanted=settled),
        Layer("disputed", "50m_cultural/ne_50m_admin_0_boundary_lines_land", wanted=unsettled),
    )),
    Level(1, 16, 2, 2048, 1.5, (
        Layer("land", LAND + "land", True),
        Layer("lakes", LAND + "lakes", True, rank(7)),
        Layer("rivers", LAND + "rivers_lake_centerlines", wanted=rank(6)),
        Layer("borders", LINES + "admin_0_boundary_lines_land", wanted=settled),
        Layer("disputed", LINES + "admin_0_boundary_lines_land", wanted=unsettled),
        Layer("states", LINES + "admin_1_states_provinces_lines", wanted=rank(4)),
        Layer("highways", LINES + "roads", wanted=lambda row: highway(row) and rank(5)(row)),
    )),
    Level(2, 64, 4, 2048, 1.5, (
        Layer("land", LAND + "land", True),
        Layer("land", LAND + "minor_islands", True),
        Layer("urban", LINES + "urban_areas", True, rank(8)),
        Layer("lakes", LAND + "lakes", True),
        Layer("rivers", LAND + "rivers_lake_centerlines"),
        Layer("borders", LINES + "admin_0_boundary_lines_land", wanted=settled),
        Layer("disputed", LINES + "admin_0_boundary_lines_land", wanted=unsettled),
        Layer("states", LINES + "admin_1_states_provinces_lines"),
        Layer("highways", LINES + "roads", wanted=highway),
        Layer("roads", LINES + "roads", wanted=road),
    )),
)  # fmt: skip
EDGE = 1 / 64  # of a square: how far its shapes go beyond it, so that no seam shows


# --- Natural Earth's files ---


def table(data: bytes) -> Iterator[Row]:
    """The rows of a .dbf file, field names in small letters."""
    count, head, size = struct.unpack("<IHH", data[4:12])
    columns = []
    at = 32
    while data[at] != 13:
        columns.append((data[at : at + 11].split(b"\0")[0].decode().lower(), data[at + 16]))
        at += 32
    for row in range(count):
        at = head + row * size + 1
        said = {}
        for name, width in columns:
            said[name] = data[at : at + width].decode("utf-8", "replace").strip(" \0")
            at += width
        yield said


def shapes(data: bytes) -> Iterator[list[Shape]]:
    """The parts of each shape of a .shp file, in degrees."""
    at = 100
    while at < len(data):
        [words] = struct.unpack(">I", data[at + 4 : at + 8])
        here = at + 8
        [kind] = struct.unpack("<I", data[here : here + 4])
        if kind == 1:
            x, y = struct.unpack("<dd", data[here + 4 : here + 20])
            yield [[(x, y)]]
        elif kind in (3, 5):
            parts, points = struct.unpack("<II", data[here + 36 : here + 44])
            starts = struct.unpack(f"<{parts}I", data[here + 44 : here + 44 + 4 * parts])
            first = here + 44 + 4 * parts
            every = [
                (x, y) for x, y in struct.iter_unpack("<dd", data[first : first + 16 * points])
            ]
            yield [every[a:b] for a, b in zip(starts, (*starts[1:], points))]
        elif kind == 0:
            yield []
        else:
            raise ValueError(f"shapes of kind {kind} are not known")
        at = here + 2 * words


def read(folder: Path, file: str) -> list[tuple[Row, list[Shape]]]:
    """What a file of Natural Earth holds; it is fetched when it is not in the folder."""
    path = folder / f"{Path(file).name}.zip"
    if not path.exists():
        print(f"Fetching {file}…")
        with urllib.request.urlopen(f"{SERVER}/{file}.zip") as answer:
            path.write_bytes(answer.read())
    with zipfile.ZipFile(path) as packed:
        [dbf, shp] = [f"{Path(file).name}.{end}" for end in ("dbf", "shp")]
        return list(zip(table(packed.read(dbf)), shapes(packed.read(shp))))


def project(x: float, y: float) -> Point:
    """Degrees to the square map that all web maps use, 0 to 1 from the west and the north."""
    y = math.radians(max(-85.0511, min(85.0511, y)))
    return (x + 180) / 360, (1 - math.asinh(math.tan(y)) / math.pi) / 2


# --- shapes ---


def joined(lines: list[Shape]) -> list[Shape]:
    """Lines that go on from one another, as one: they are shortened better, and take less room."""
    ends: dict[Point, list[int]] = defaultdict(list)
    for k, line in enumerate(lines):
        ends[line[0]].append(k)
        ends[line[-1]].append(k)
    used = [False] * len(lines)
    result = []
    for k, line in enumerate(lines):
        if used[k]:
            continue
        used[k] = True
        line = list(line)
        for _ in range(2):  # onward from its end, then from its beginning
            while len(ends[line[-1]]) == 2:
                other = next((n for n in ends[line[-1]] if not used[n]), None)
                if other is None:
                    break
                used[other] = True
                more = lines[other]
                line += more[1:] if more[0] == line[-1] else more[-2::-1]
            line.reverse()
        result.append(line)
    return result


def shortened(shape: Shape, within: float) -> Shape:
    """The shape with fewer points, none of those left out further than `within` from it."""
    keep = [False] * len(shape)
    keep[0] = keep[-1] = True
    todo = [(0, len(shape) - 1)]
    least = within * within
    while todo:
        first, last = todo.pop()
        if last - first < 2:
            continue
        ax, ay = shape[first]
        bx, by = shape[last]
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        furthest, at = -1.0, first
        for k in range(first + 1, last):
            px, py = shape[k][0] - ax, shape[k][1] - ay
            along = (px * dx + py * dy) / length if length else 0.0
            along = 0.0 if along < 0 else 1.0 if along > 1 else along
            off = (px - along * dx) ** 2 + (py - along * dy) ** 2
            if off > furthest:
                furthest, at = off, k
        if furthest > least:
            keep[at] = True
            todo += [(first, at), (at, last)]
    return [point for point, kept in zip(shape, keep) if kept]


def cut(shape: Shape, axis: int, at: float, above: bool, filled: bool) -> list[Shape]:
    """The part of a shape on one side of a line: one piece for an area, any number for a line."""
    if filled and shape[0] != shape[-1]:
        shape = [*shape, shape[0]]  # an area's last side goes back to where it began
    kept = [point[axis] >= at if above else point[axis] <= at for point in shape]
    if all(kept):
        return [shape]
    if not any(kept):
        return []

    def crossing(a: Point, b: Point) -> Point:
        part = (at - a[axis]) / (b[axis] - a[axis])
        other = a[1 - axis] + part * (b[1 - axis] - a[1 - axis])
        return (at, other) if axis == 0 else (other, at)

    pieces: list[Shape] = []
    piece: Shape = []
    for k, point in enumerate(shape):
        if k and kept[k] != kept[k - 1]:
            piece.append(crossing(shape[k - 1], point))
            if not kept[k] and not filled:
                pieces.append(piece)
                piece = []
        if kept[k]:
            piece.append(point)
    pieces.append(piece)
    return [piece for piece in pieces if len(piece) > 1]


def spread(
    shape: Shape, across: int, filled: bool, box: tuple[int, int, int, int]
) -> Iterator[tuple[int, int, Shape]]:
    """The parts of a shape in each square, halving the map until one is left."""
    left, top, right, bottom = box
    if right - left == 1 and bottom - top == 1:
        yield left, top, shape
        return
    axis = 0 if right - left >= bottom - top else 1
    middle = (left + right) // 2 if axis == 0 else (top + bottom) // 2
    for above, edge in ((False, middle + EDGE), (True, middle - EDGE)):
        half = (
            (middle if above else left, top, right if above else middle, bottom)
            if axis == 0
            else (left, middle if above else top, right, bottom if above else middle)
        )
        for piece in cut(shape, axis, edge / across, above, filled):
            yield from spread(piece, across, filled, half)


# --- packing ---


def packed(lines: Iterable[list[tuple[int, int]]]) -> str:
    """For each line how many points it has, and each point as its distance from the one before; the
    numbers in groups of five bits, a letter for each."""
    letters: list[str] = []

    def put(value: int) -> None:
        while value >= 32:
            letters.append(LETTERS[32 + (value & 31)])
            value >>= 5
        letters.append(LETTERS[value])

    x = y = 0
    for line in lines:
        put(len(line))
        for here, there in line:
            for step in (here - x, there - y):
                put(step * 2 if step >= 0 else -step * 2 - 1)
            x, y = here, there
    return "".join(letters)


LETTERS = [chr(k) for k in range(35, 99)]  # no quotation mark
LETTERS[57] = "~"  # and no \


def whole(shape: Shape, across: int, units: int, left: int, top: int) -> list[tuple[int, int]]:
    """In whole units of a square, without points that fall together."""
    result: list[tuple[int, int]] = []
    for x, y in shape:
        point = (round((x * across - left) * units), round((y * across - top) * units))
        if not result or result[-1] != point:
            result.append(point)
    return result


def area(line: list[tuple[int, int]]) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(line, line[1:] + line[:1]))) / 2


# --- the map ---


def squares(folder: Path, level: Level) -> dict[tuple[int, int], dict[str, str]]:
    """Each square of a level that has anything: its layers, packed."""
    found: dict[tuple[int, int], dict[str, list[list[tuple[int, int]]]]] = {}
    within = level.within / (level.across * level.units)
    for layer in level.layers:
        every = [
            [project(*point) for point in shape]
            for row, parts in read(folder, layer.file)
            if layer.wanted(row)
            for shape in parts
            if len(shape) > 1
        ]
        for shape in every if layer.filled else joined(every):
            shape = shortened(shape, within)
            all_ = (0, 0, level.across, level.across)
            for left, top, piece in spread(shape, level.across, layer.filled, all_):
                line = whole(piece, level.across, level.units, left, top)
                if layer.filled and line and line[0] == line[-1]:
                    line.pop()
                if len(line) < (3 if layer.filled else 2) or layer.filled and area(line) < 4:
                    continue
                found.setdefault((left, top), defaultdict(list))[layer.name].append(line)
    return {
        place: {name: packed(lines) for name, lines in layers.items()}
        for place, layers in sorted(found.items())
    }


def names(folder: Path) -> dict[str, list[object]]:
    """Countries and towns: where they are, from which zoom they are shown, and what they are called.
    Those that matter most come first."""

    def at(x: float, y: float) -> list[object]:
        return [round(part * 1e6) for part in project(x, y)]

    countries = [
        (
            number(row["min_label"]),
            [*at(number(row["label_x"]), number(row["label_y"]))],
            row["name"],
        )
        for row, _ in read(folder, LINES + "admin_0_countries")
    ]
    towns = [
        (number(row["min_zoom"]), -number(row["pop_max"]), at(*parts[0][0]), row)
        for row, parts in read(folder, LINES + "populated_places")
        if parts and "station" not in row["featurecla"].lower()
    ]
    return {
        "countries": [[*place, zoom, name] for zoom, place, name in sorted(countries, key=str)],
        "towns": [
            [*place, zoom, row["name"], int(row["featurecla"].startswith("Admin-0 capital"))]
            for zoom, _, place, row in sorted(towns, key=lambda one: one[:2])
        ],
    }


def make(folder: Path, to: Path = TO) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    to.mkdir(parents=True, exist_ok=True)
    for old in to.glob("*.js"):
        old.unlink()

    all_of_it = hashlib.sha256()

    def write(name: str, data: object) -> None:
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        all_of_it.update(text.encode())
        (to / f"{name}.js").write_text(f'qfoto.world("{name}",{text});\n', "utf-8")

    there: list[str] = []
    for level in reversed(LEVELS):
        made = squares(folder, level)
        files: dict[str, dict[str, dict[str, str]]] = defaultdict(dict)
        for (left, top), layers in made.items():
            file = f"{level.number}-{left // level.together}-{top // level.together}"
            files[file][f"{left}-{top}"] = layers
        if level.number:
            for file, those in files.items():
                write(file, those)
            there += files
        print(f"level {level.number}: {len(made)} squares, {sum(map(size, made.values())):,} bytes")
    cuts = [[level.across, level.together, level.units] for level in LEVELS]
    write("names", names(folder))
    mark = all_of_it.hexdigest()[:16]  # so that this file alone tells one map from another
    write("world", {"made": mark, "levels": cuts, "squares": sorted(there), **made[0, 0]})


def size(layers: dict[str, str]) -> int:
    return sum(map(len, layers.values()))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    make(Path(sys.argv[1]))
