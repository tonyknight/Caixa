"""Pictures of the faces marked and named in the photos (D25).

Up to twelve for each name, the largest, cut upright from the full-size photo with some space around
them. `.qfoto/faces/faces.json` lists them by name, the largest first. A picture is named by its
photo's fingerprint and the face's place in it, so whether one is still right needs no other record.
"""

from __future__ import annotations

import json
import math
from io import BytesIO
from itertools import groupby
from pathlib import Path
from typing import Any, Callable, NamedTuple

from PIL import Image

from qfoto import convert, pictures
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool
from qfoto.files import write_bytes, write_text
from qfoto.kinds import content_of
from qfoto.library import Library
from qfoto.parallel import Workers
from qfoto.regions import Region, upright

MANY = 12  # for each name
SPACE = 1.6  # times the longer side of the face
LONGEST = 512  # pixels
QUALITY = 85
LIST = "faces.json"

# The largest faces of each name; a photo there twice counts once. Photos that are missing count too:
# their drive may only be unplugged, and what was cut from them stays.
LARGEST = f"""
WITH face AS (
  SELECT person_name, photo_id, file_path, substr(original_sha256, 1, 16) AS mark, left_edge, top_edge,
         r.width AS wide, r.height AS high, image_width, image_height, region_scheme, cx_orientation,
         cx_width, cx_height, r.width * cx_width * r.height * cx_height AS size,
         row_number() OVER (PARTITION BY person_id, original_sha256, left_edge, top_edge
                            ORDER BY photo_id) AS copy
  FROM cx_face_region r JOIN cx_person USING (person_id) JOIN cx_photo USING (photo_id)
  WHERE trashed_at IS NULL AND media_kind = 'photo' AND cx_width > 0
), ranked AS (
  SELECT *, row_number() OVER (PARTITION BY person_name ORDER BY size DESC, mark, left_edge) AS place
  FROM face WHERE copy = 1
)
SELECT * FROM ranked WHERE place <= {MANY} ORDER BY person_name, place
"""


class Face(NamedTuple):
    """A face to be cut out of a photo."""

    person: str
    photo: str  # the photo's lasting name
    path: str
    region: Region  # upright
    pixels: int  # of its longer side, in the full-size photo

    @property
    def file(self) -> str:
        r = self.region
        place = "-".join(str(round(1000 * v)) for v in (r.left, r.top, r.width, r.height))
        return f"{self.photo}-{place}.jpg"


def largest(library: Library) -> list[Face]:
    """The faces there should be pictures of."""
    faces = []
    ask = library.database.execute(LARGEST)
    columns = [one[0] for one in ask.description]
    for row in ask:
        one = dict(zip(columns, row))
        size = (one["cx_width"], one["cx_height"])
        turn = one["cx_orientation"] or 1
        applied = (one["image_width"], one["image_height"]) if one["image_width"] else None
        region = Region(
            *(one["left_edge"], one["top_edge"], one["wide"], one["high"]),
            applied=applied,
            scheme=one["region_scheme"],
        )
        region = upright(region, turn, size[::-1] if turn >= 5 else size)
        pixels = round(max(region.width * size[0], region.height * size[1]))
        faces.append(Face(one["person_name"], one["mark"], one["file_path"], region, pixels))
    return faces


def cut(image: Image.Image, profile: bytes | None, region: Region) -> bytes:
    """A square picture of one face. At the photo's edge the square moves in rather than shrinks."""
    wide, high = image.size
    side = SPACE * max(region.width * wide, region.height * high)
    side = min(math.ceil(max(side, 1)), wide, high)
    left = (region.left + region.width / 2) * wide - side / 2
    top = (region.top + region.height / 2) * high - side / 2
    x, y = round(min(max(left, 0), wide - side)), round(min(max(top, 0), high - side))
    face = image.crop((x, y, x + side, y + side))
    if side > LONGEST:
        face = face.resize((LONGEST, LONGEST), Image.Resampling.LANCZOS)
    out = BytesIO()
    pictures.in_srgb(face, profile).save(
        out, "JPEG", quality=QUALITY, optimize=True, icc_profile=pictures.srgb()
    )
    return out.getvalue()


def refresh(
    library: Library,
    *,
    workers: int | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> int:
    """Cut out the faces that have no picture yet, remove pictures no longer listed, and say how
    many were cut. A photo that cannot be read has none: its thumbnail's state already says so."""
    faces = largest(library)
    folder = library.faces
    there = {path.name for path in folder.glob("*.jpg")} if folder.is_dir() else set()
    missing = sorted((one for one in faces if one.file not in there), key=lambda one: one.path)
    photos = [list(some) for _, some in groupby(missing, key=lambda one: one.path)]
    made: set[str] = set()
    with Workers(workers) as pool:

        def work(some: list[Face]) -> list[str]:
            return _cut_all(library.root, folder, some, pool.exiftool)

        for names in pool.in_order(work, photos):
            made.update(names)
            if cancelled():
                break
    listed: dict[str, list[dict[str, Any]]] = {}
    for one in faces:
        if one.file in there or one.file in made:
            said = {"file": one.file, "photo": one.photo, "pixels": one.pixels}
            listed.setdefault(one.person, []).append(said)
    if listed or folder.is_dir():
        write_text(folder / LIST, json.dumps(listed, ensure_ascii=False, indent=1) + "\n")
    for name in there - {one.file for one in faces}:
        (folder / name).unlink(missing_ok=True)
    return len(made)


def _cut_all(root: Path, folder: Path, faces: list[Face], tool: Exiftool) -> list[str]:
    path = root / faces[0].path
    try:
        content = content_of(path) or ""
        image, profile, _ = convert.picture(path, content, tool)
    except (OSError, QfotoError):
        return []
    for one in faces:
        write_bytes(folder / one.file, cut(image, profile, one.region))
    return [one.file for one in faces]


def forget(library: Library, photo_id: int) -> None:
    """A photo has changed: the faces cut from it are no longer right."""
    [(mark,)] = library.database.execute(
        "SELECT substr(original_sha256, 1, 16) FROM cx_photo WHERE photo_id = ?", (photo_id,)
    )
    for path in library.faces.glob(f"{mark}-*.jpg"):
        path.unlink(missing_ok=True)
