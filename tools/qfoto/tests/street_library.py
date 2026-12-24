"""Give a library made-up street maps of where its photos were taken, for the browser's tests:
`python tests/street_library.py <library> <a folder for the map>`."""

from __future__ import annotations

import sys
from pathlib import Path

import made_map

from qfoto import commands, streets
from qfoto.library import Library


def give(root: Path, folder: Path) -> int:
    """How many squares there are then."""
    with Library.open(root, read_only=True) as library:
        archive = made_map.write(folder / "made.pmtiles", streets.wanted(library))
    return commands.maps(root, source=str(archive)).got


if __name__ == "__main__":
    print(give(*map(Path, sys.argv[1:])))
