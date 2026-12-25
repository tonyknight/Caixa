"""The map made from Natural Earth: shapes cut into squares, shortened and packed."""

from __future__ import annotations

import json
import math
import random
import struct
import zipfile
from importlib import resources
from pathlib import Path

import pytest

from qfoto import world
from qfoto.library import Library
from qfoto import index


def unpacked(text: str) -> list[list[tuple[int, int]]]:
    """What the page's `Chart.unpack` does."""
    letters = iter(world.LETTERS.index(letter) for letter in text)
    lines = []
    x = y = 0

    def number() -> int:
        value = shift = 0
        for bits in letters:
            value += (bits & 31) << shift
            shift += 5
            if bits < 32:
                return value
        raise EOFError

    while True:
        try:
            count = number()
        except EOFError:
            return lines
        line = []
        for _ in range(count):
            steps = [-(n + 1) // 2 if n & 1 else n // 2 for n in (number(), number())]
            x, y = x + steps[0], y + steps[1]
            line.append((x, y))
        lines.append(line)


def test_packing_loses_nothing_and_needs_no_quoting() -> None:
    chance = random.Random(3)
    lines = [
        [(chance.randrange(-200, 9000), chance.randrange(-200, 9000)) for _ in range(n)]
        for n in (3, 1, 200, 2)
    ]
    text = world.packed(lines)
    assert unpacked(text) == lines
    assert json.dumps(text) == f'"{text}"'


def star(points: int, chance: random.Random) -> world.Shape:
    """A ragged area that goes in and out of many squares."""
    turned = [
        (0.5 + math.cos(a) * r, 0.5 + math.sin(a) * r)
        for k in range(points)
        for a, r in [(k / points * math.tau, chance.uniform(0.15, 0.48))]
    ]
    return [*turned, turned[0]]


@pytest.mark.parametrize("seed", range(5))
def test_an_area_cut_into_squares_covers_as_much(
    seed: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world, "EDGE", 0)
    shape = star(300, random.Random(seed))
    whole = [(round(x * 1e6), round(y * 1e6)) for x, y in shape]
    pieces = list(world.spread(shape, 8, True, (0, 0, 8, 8)))
    assert len({(left, top) for left, top, _ in pieces}) > 30
    parts = 0.0
    for left, top, piece in pieces:
        assert all(left <= x * 8 + 1e-9 and x * 8 - 1e-9 <= left + 1 for x, _ in piece)
        assert all(top <= y * 8 + 1e-9 and y * 8 - 1e-9 <= top + 1 for _, y in piece)
        parts += world.area([(round(x * 1e6), round(y * 1e6)) for x, y in piece])
    assert parts == pytest.approx(world.area(whole), rel=1e-4)


def test_a_line_cut_into_squares_is_as_long(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(world, "EDGE", 0)
    shape = star(300, random.Random(9))

    def length(line: world.Shape) -> float:
        return sum(math.dist(a, b) for a, b in zip(line, line[1:]))

    pieces = [piece for *_, piece in world.spread(shape, 8, False, (0, 0, 8, 8))]
    assert sum(map(length, pieces)) == pytest.approx(length(shape))


def test_shortening_stays_near_and_keeps_the_ends() -> None:
    wave = [(k / 1000, math.sin(k / 50) / 100) for k in range(1000)]
    short = world.shortened(wave, 0.0005)
    assert len(short) < 100 and short[0] == wave[0] and short[-1] == wave[-1]
    for x, y in wave:
        assert (
            min(
                abs(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]) - y)
                for a, b in zip(short, short[1:])
                if a[0] <= x <= b[0]
            )
            < 0.0007
        )


def test_lines_that_go_on_from_each_other_become_one() -> None:
    a, b, c, d, e = [(float(k), 0.0) for k in range(5)]
    assert world.joined([[a, b], [c, b], [c, d]]) in ([[a, b, c, d]], [[d, c, b, a]])
    assert len(world.joined([[a, b], [b, c], [b, d]])) == 3  # a crossing
    [ring] = world.joined([[a, b], [b, c], [c, a]])
    assert ring[0] == ring[-1] and len(ring) == 4
    assert len(world.joined([[a, b], [d, e]])) == 2


def natural_earth(folder: Path, file: str, rows: list[tuple[world.Row, list[world.Shape]]]) -> None:
    """A file as Natural Earth has it, with these rows."""
    fields = list(rows[0][0])
    dbf = (
        b"\x03"
        + bytes(3)
        + struct.pack("<IHH", len(rows), 33 + 32 * len(fields), 1 + 40 * len(fields))
    )
    dbf += bytes(20) + b"".join(
        name.upper().encode().ljust(11, b"\0") + b"C" + bytes(4) + bytes([40]) + bytes(15)
        for name in fields
    )
    dbf += b"\r" + b"".join(
        b" " + b"".join(row[name].encode().ljust(40) for name in fields) for row, _ in rows
    )
    shp = bytes(100)
    for k, (_, parts) in enumerate(rows):
        if len(parts[0]) == 1:
            body = struct.pack("<Idd", 1, *parts[0][0])
        else:
            points = [point for part in parts for point in part]
            starts = [sum(map(len, parts[:n])) for n in range(len(parts))]
            body = struct.pack("<I32xII", 5, len(parts), len(points))
            body += struct.pack(f"<{len(parts)}I", *starts)
            body += b"".join(struct.pack("<dd", *point) for point in points)
        shp += struct.pack(">II", k + 1, len(body) // 2) + body
    with zipfile.ZipFile(folder / f"{Path(file).name}.zip", "w") as packed:
        packed.writestr(f"{Path(file).name}.dbf", dbf)
        packed.writestr(f"{Path(file).name}.shp", shp)


def test_making_the_map(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """From a small world of one island with a lake, a border across it and two towns."""
    island = [(-20.0, 20.0), (30.0, 20.0), (30.0, 60.0), (-20.0, 60.0), (-20.0, 20.0)]
    lake = [(1.0, 41.0), (3.0, 41.0), (3.0, 43.0), (1.0, 43.0), (1.0, 41.0)]
    plain = {
        "scalerank": "1",
        "featurecla": "International boundary",
        "type": "",
        "expressway": "0",
    }
    for level in world.LEVELS:
        for layer in level.layers:
            shape = island if layer.name == "land" else lake
            if not layer.filled:
                shape = [(10.0, 20.0), (10.0, 60.0)]
            natural_earth(tmp_path, layer.file, [(plain, [shape])])
    country = {"min_label": "2", "label_x": "5", "label_y": "40", "name": "Ísland"}
    natural_earth(tmp_path, world.LINES + "admin_0_countries", [(country, [island])])
    town = {"min_zoom": "4", "pop_max": "10", "featurecla": "Admin-0 capital", "name": "Vila"}
    other = {**town, "min_zoom": "3", "featurecla": "Populated place", "name": "Outra"}
    natural_earth(
        tmp_path,
        world.LINES + "populated_places",
        [(town, [[(5.0, 41.0)]]), (other, [[(6.0, 41.0)]])],
    )
    world.make(tmp_path, tmp_path / "made")
    said = {
        path.stem: json.loads(path.read_text("utf-8")[len(f'qfoto.world("{path.stem}",') : -3])
        for path in (tmp_path / "made").iterdir()
    }
    first = said["world"]
    assert sorted(first["squares"]) == sorted(set(said) - {"world", "names"})
    assert first["levels"] == [[1, 1, 16384], [16, 2, 2048], [64, 4, 2048]]
    [ring] = unpacked(first["land"])
    corners = {(round(x), round(y)) for x, y in ring}
    left, top = world.project(-20, 60)
    assert (round(left * 16384), round(top * 16384)) in corners and len(corners) == 4
    assert len(unpacked(first["borders"])) == 1 and "disputed" not in first
    assert said["names"]["countries"][0][2:] == [2.0, "Ísland"]
    assert [one[3:] for one in said["names"]["towns"]] == [["Outra", 0], ["Vila", 1]]
    # The same again is the same, and is told by `made`.
    world.make(tmp_path, tmp_path / "again")
    assert (tmp_path / "again/world.js").read_text() == (tmp_path / "made/world.js").read_text()


def test_the_map_that_comes_with_qfoto() -> None:
    files = [one for one in (resources.files("qfoto") / "gallery" / "world").iterdir()]
    assert 200 < len(files) < 400
    assert sum(len(one.read_bytes()) for one in files) < 8_000_000


def test_a_library_gets_the_map_once(tmp_path: Path) -> None:
    with Library.create(tmp_path / "library") as library:
        assert index.write(library) > 200
        there = library.gallery / "app" / "world"
        assert (there / "names.js").exists()
        (there / "names.js").unlink()  # (would be written again if the files were compared)
        assert index.write(library) == 0
        (there / "world.js").write_text("of an older qfoto")
        (there / "9-9-9.js").write_text("of an older qfoto")
        assert index.write(library) > 200
        assert (there / "names.js").exists() and not (there / "9-9-9.js").exists()
