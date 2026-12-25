"""Reading a PMTiles archive: a whole map in one file, cut into tiles, of which any few can be read
without the rest, from a disk or from a server (github.com/protomaps/PMTiles, version 3)."""

from __future__ import annotations

import gzip
import struct
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, NamedTuple

from qfoto import __version__
from qfoto.errors import QfotoError

Place = tuple[int, int, int]  # zoom, across, down
HEAD = 16384  # bytes at the start, which hold the header and the first directory
TRIES = 4


class NotThere(QfotoError):
    """The server has no such file."""


class Part(NamedTuple):
    """Where a tile is in the archive."""

    first: int
    length: int


def number_of(zoom: int, x: int, y: int) -> int:
    """The number of a tile: along a Hilbert curve, zoom after zoom, so that neighbours are near."""
    number: int = (4**zoom - 1) // 3
    side = 1 << zoom
    half = side >> 1
    while half:
        right, below = int(bool(x & half)), int(bool(y & half))
        number += half * half * ((3 * right) ^ below)
        if not below:
            if right:
                x, y = side - 1 - x, side - 1 - y
            x, y = y, x
        half >>= 1
    return number


@dataclass
class _Entry:
    number: int
    run: int  # how many tiles from here are this one; 0: it is a further directory
    length: int
    first: int = 0


def _directory(data: bytes) -> list[_Entry]:
    at = 0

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

    count = take()
    entries, number = [], 0
    for _ in range(count):
        number += take()
        entries.append(_Entry(number, 1, 0))
    for one in entries:
        one.run = take()
    for one in entries:
        one.length = take()
    for k, one in enumerate(entries):
        said = take()
        one.first = said - 1 if said else entries[k - 1].first + entries[k - 1].length
    return entries


Each = Callable[[Callable[[_Entry], list[_Entry]], list[_Entry]], Iterable[list[_Entry]]]


class Archive:
    """A PMTiles file, by its path or its address. May be read by many threads at once."""

    def __init__(self, source: str) -> None:
        self.source = source
        self._far = source.startswith(("http://", "https://"))
        start = self.read(0, HEAD)
        if start[:7] != b"PMTiles" or start[7] != 3:
            raise QfotoError(f"{source} is not a map qfoto can read (PMTiles, version 3).")
        root, root_length, _, _, self._leaves, _, self._tiles = struct.unpack("<7Q", start[8:64])
        inside, tile = start[97], start[98]
        if inside not in (1, 2) or tile not in (1, 2) or start[99] != 1:
            raise QfotoError(f"{source} is a map of another kind than qfoto can read.")
        self._packed, self.packed = inside == 2, tile == 2
        self.most = start[101]  # the closest zoom
        within = root + root_length <= len(start)
        first = start[root : root + root_length] if within else self.read(root, root_length)
        self._root = _directory(gzip.decompress(first) if self._packed else first)
        self._further: dict[int, list[_Entry]] = {}
        self._guard = threading.Lock()

    def read(self, first: int, length: int) -> bytes:
        if not self._far:
            with Path(self.source).expanduser().open("rb") as file:
                file.seek(first)
                return file.read(length)
        asked = {
            "Range": f"bytes={first}-{first + length - 1}",
            "User-Agent": f"qfoto/{__version__}",
        }
        for again in range(TRIES):
            try:
                request = urllib.request.Request(self.source, headers=asked)
                with urllib.request.urlopen(request, timeout=30) as answer:
                    if answer.status != 206:  # (or it would send all of it, which is enormous)
                        raise QfotoError(f"{self.source} cannot be read in parts.")
                    data: bytes = answer.read()
                if len(data) == length or first == 0:
                    return data
                wrong = "the answer was cut short"
            except urllib.error.HTTPError as error:
                if error.code in (403, 404):
                    raise NotThere(f"There is no map at {self.source}.") from error
                wrong = f"the server said {error.code}"
            except OSError as error:  # (no network, a name that is not found, a time-out)
                wrong = str(getattr(error, "reason", "") or error)
            if again < TRIES - 1:
                time.sleep(0.5 * 2**again)
        raise QfotoError(f"Street maps could not be downloaded: {wrong}.")

    def find(self, places: Iterable[Place], each: Each = map) -> dict[Place, Part]:
        """Where these tiles are; those the archive does not have are left out. `each` works as `map`
        does, and may read several directories at once."""
        found = {}
        looking = [(self._root, sorted((number_of(*place), place) for place in places))]
        for _ in range(4):
            further: dict[int, tuple[_Entry, list[tuple[int, Place]]]] = {}
            for entries, some in looking:
                for number, place in some:
                    one = _at(entries, number)
                    if one is None:
                        continue
                    if one.run:
                        found[place] = Part(self._tiles + one.first, one.length)
                    else:
                        further.setdefault(one.first, (one, []))[1].append((number, place))
            if not further:
                break
            read = each(self._directory, [one for one, _ in further.values()])
            looking = list(zip(read, [some for _, some in further.values()]))
        return found

    def _directory(self, one: _Entry) -> list[_Entry]:
        with self._guard:
            there = self._further.get(one.first)
        if there is None:
            data = self.read(self._leaves + one.first, one.length)
            there = _directory(gzip.decompress(data) if self._packed else data)
            with self._guard:
                self._further[one.first] = there
        return there


def _at(entries: list[_Entry], number: int) -> _Entry | None:
    """The entry a tile is under: the last that does not begin after it."""
    low, high = 0, len(entries)
    while low < high:
        middle = (low + high) // 2
        if entries[middle].number <= number:
            low = middle + 1
        else:
            high = middle
    if not low:
        return None
    one = entries[low - 1]
    return one if not one.run or number < one.number + one.run else None
