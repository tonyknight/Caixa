"""A small made-up map in one file (PMTiles, version 3), for the street maps' tests: the same few
streets, houses and a park in every square, so that no one's map is copied here."""

from __future__ import annotations

import gzip
import struct
from collections.abc import Iterable
from pathlib import Path

from qfoto.pmtiles import Place, number_of

AVENUE, LANE = "Avenida das Fotografias", "Rua da Câmara"


def _varint(value: int) -> bytes:
    out = bytearray()
    while value > 127:
        out.append(value & 127 | 128)
        value >>= 7
    return bytes(out + bytes([value]))


def _part(field: int, data: bytes) -> bytes:
    return _varint(field << 3 | 2) + _varint(len(data)) + data


def _zigzag(value: int) -> int:
    return value * 2 if value >= 0 else -value * 2 - 1


def _drawn(lines: list[list[tuple[int, int]]], closed: bool) -> bytes:
    said, x, y = [], 0, 0
    for line in lines:
        for k, (a, b) in enumerate(line):
            if k < 2:
                said.append(9 if k == 0 else (len(line) - 1) << 3 | 2)
            said += [_zigzag(a - x), _zigzag(b - y)]
            x, y = a, b
        if closed:
            said.append(15)
    return b"".join(map(_varint, said))


def layer(
    name: str, features: list[tuple[int, dict[str, object], list[list[tuple[int, int]]]]]
) -> bytes:
    keys: list[str] = []
    values: list[object] = []
    out = _part(1, name.encode())
    for kind, tags, lines in features:
        said = []
        for key, value in tags.items():
            if key not in keys:
                keys.append(key)
            if value not in values:
                values.append(value)
            said += [keys.index(key), values.index(value)]
        out += _part(
            2,
            _part(2, b"".join(map(_varint, said)))
            + _varint(3 << 3)
            + _varint(kind)
            + _part(4, _drawn(lines, kind == 3)),
        )
    for key in keys:
        out += _part(3, key.encode())
    for value in values:
        data = (
            _part(1, value.encode())
            if isinstance(value, str)
            else _varint(4 << 3) + _varint(int(str(value)))
        )
        out += _part(4, data)
    return _part(3, out + _varint(5 << 3) + _varint(4096) + _varint(15 << 3) + _varint(2))


def box(left: int, top: int, right: int, bottom: int) -> list[tuple[int, int]]:
    return [(left, top), (right, top), (right, bottom), (left, bottom)]


TOWN = b"".join([
    layer("earth", [(3, {"kind": "earth"}, [box(-64, -64, 4160, 4160)])]),
    layer("landuse", [(3, {"kind": "park"}, [box(300, 300, 1500, 1200)]), (3, {"kind": "school"}, [box(9, 9, 99, 99)])]),
    layer("water", [(3, {"kind": "water"}, [box(3000, -64, 3600, 4160)])]),
    layer("buildings", [(3, {"kind": "building"}, [box(2100, 300, 2400, 600), box(2500, 300, 2700, 600)])]),
    layer("roads", [
        (2, {"kind": "major_road", "name": AVENUE}, [[(-500, 2048), (4600, 2048)]]),
        (2, {"kind": "minor_road", "name": LANE}, [[(1800, -64), (1800, 3000)]]),
        (2, {"kind": "path", "kind_detail": "sidewalk"}, [[(0, 0), (900, 0)]]),
        (2, {"kind": "rail"}, [[(0, 3500), (4096, 3000)]]),
    ]),
    layer("places", [(1, {"kind": "neighbourhood", "name": "Bairro Alto"}, [[(1000, 1500)]]), (1, {"kind": "locality", "kind_detail": "town", "name": "Beyond"}, [[(4100, 1500)]])]),
])  # fmt: skip
SEA = layer("water", [(3, {"kind": "ocean"}, [box(-64, -64, 4160, 4160)])])


def _directory(entries: list[tuple[int, int, int, int]]) -> bytes:
    """Entries of `(number, run, length, first)`."""
    out, before = _varint(len(entries)), 0
    for number, *_ in entries:
        out += _varint(number - before)
        before = number
    out += b"".join(_varint(run) for _, run, _, _ in entries)
    out += b"".join(_varint(length) for _, _, length, _ in entries)
    for k, (_, _, _, first) in enumerate(entries):
        follows = k and first == entries[k - 1][3] + entries[k - 1][2]
        out += _varint(0 if follows else first + 1)
    return gzip.compress(out)


def write(
    path: Path, places: Iterable[Place], sea: Iterable[Place] = (), town: bytes = TOWN
) -> Path:
    """An archive with a town in some squares and the sea in others, in two levels of directories."""
    tiles, entries = b"", []
    kinds = {**{place: town for place in places}, **{place: SEA for place in sea}}
    for place in sorted(kinds, key=lambda one: number_of(*one)):
        data = gzip.compress(kinds[place], mtime=0)
        entries.append((number_of(*place), 1, len(data), len(tiles)))
        tiles += data
    leaves, tops = b"", []
    for k in range(0, len(entries), 4):
        leaf = _directory(entries[k : k + 4])
        tops.append((entries[k][0], 0, len(leaf), len(leaves)))
        leaves += leaf
    root = _directory(tops)
    about = gzip.compress(b"{}")
    at = 127
    offsets = []
    for data in (root, about, leaves, tiles):
        offsets += [at, len(data)]
        at += len(data)
    head = b"PMTiles\3" + struct.pack("<8Q3Q", *offsets, len(entries), len(entries), len(entries))
    head += bytes([1, 2, 2, 1, 0, 15]) + bytes(25)
    path.write_bytes(head + root + about + leaves + tiles)
    return path
