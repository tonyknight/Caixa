"""The two thumbnails of every photo (Rules, section 7)."""

from __future__ import annotations

from typing import NamedTuple

VERSION = 2  # thumbnail_spec_version


class Size(NamedTuple):
    folder: str
    longest: int  # pixels of the longest side, or the photo's own if smaller
    quality: int


LARGE = Size("large", 1080, 70)
SMALL = Size("small", 250, 40)
