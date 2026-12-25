"""Pictures of the faces marked and named in the photos (D25).

A face is cut out about a fifth larger than it is marked, to have all of it, and is saved as its
photo's nested tag says: a face named Ana Silva, in a photo with the tag `People|Family|Ana Silva`, goes
into `.qfoto/faces/People/Family/Ana Silva/`, under the photo's own name. A name that no nested tag of
the photo ends in has no picture. `.qfoto/faces/faces.json` lists the pictures by name, the largest
faces first, and what each was made from, so that a change is noticed.
"""

from __future__ import annotations

import json
import math
import os
import unicodedata
from collections import defaultdict
from functools import cache
from io import BytesIO
from itertools import groupby
from pathlib import Path
from typing import Any, Callable, NamedTuple

from PIL import Image

from qfoto import convert, naming, people, pictures
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool
from qfoto.files import write_bytes, write_text
from qfoto.kinds import content_of
from qfoto.library import Library
from qfoto.nested import SEPARATOR
from qfoto.parallel import Workers
from qfoto.regions import Region

VERSION = 1  # of how they are cut: another one has all of them cut again
MORE = 0.2  # of the marked width and height
LONGEST = 512  # pixels
QUALITY = 85
LIST = "faces.json"

# Photos that are missing count too: their drive may only be unplugged, and what was cut from them
# stays.
NAMED = """
SELECT photo_id, person_name, file_path, file_name, original_sha256, coalesce(file_sha256, ''),
       cx_width, cx_height, left_edge, top_edge, width, height
FROM cx_face_region JOIN cx_person USING (person_id) JOIN cx_photo USING (photo_id)
WHERE trashed_at IS NULL AND media_kind = 'photo' AND cx_width > 0 AND cx_height > 0
ORDER BY photo_id, left_edge, top_edge, person_name, region_id
"""
TAGS = """
SELECT DISTINCT photo_id, tag_path FROM cx_photo_tag JOIN cx_tag USING (tag_id)
WHERE photo_id IN (SELECT photo_id FROM cx_face_region WHERE person_id IS NOT NULL)
"""


class Face(NamedTuple):
    """A face to be cut out of a photo."""

    person: str
    file: str  # where its picture goes, from the folder of all of them
    photo: str  # the photo's lasting name
    path: str
    size: tuple[int, int]  # of the photo
    region: Region
    made_from: str  # the photo's content and the place in it

    @property
    def pixels(self) -> int:
        """Of its longer side, in the full-size photo."""
        return round(max(self.region.width * self.size[0], self.region.height * self.size[1]))


def wanted(library: Library) -> list[Face]:
    """The faces there should be pictures of, photo by photo."""
    paths: dict[tuple[int, str], list[str]] = defaultdict(list)
    same = cache(people.same)
    for photo_id, path in library.database.execute(TAGS):
        paths[photo_id, same(path.rsplit(SEPARATOR, 1)[-1])].append(path)
    faces, seen = [], set()
    folders: dict[str, str] = {}
    taken: set[str] = set()
    for photo_id, name, path, file_name, original, now, wide, high, *place in library.database.execute(NAMED):  # fmt: skip
        tags = paths.get((photo_id, same(name)))
        if not tags or (name, original, *place) in seen:  # (a photo there twice counts once)
            continue
        seen.add((name, original, *place))
        folder = _folder(min(tags, key=lambda tag: (-tag.count(SEPARATOR), tag)), folders)
        for chosen in naming.choices(os.path.splitext(file_name)[0] + ".jpg"):
            file = f"{folder}/{chosen}"
            if _key(file) not in taken:
                break
        taken.add(_key(file))
        made_from = "-".join([str(VERSION), now[:16], *(str(round(1000 * v)) for v in place)])
        region = Region(*place)
        faces.append(Face(name, file, original[:16], path, (wide, high), region, made_from))
    return faces


def _folder(tag: str, folders: dict[str, str]) -> str:
    """A nested tag as folders. Two spellings that some disks take for one are one, as first written."""
    path = ""
    for level in tag.split(SEPARATOR):
        path += "/" * bool(path) + naming.safe(level)
        path = folders.setdefault(_key(path), path)
    return path


def _key(path: str) -> str:
    return unicodedata.normalize("NFC", path).casefold()


def _around(region: Region) -> tuple[float, float, float, float]:
    """The region and some of what is around it, as far as the photo goes: left, top, right, bottom."""
    x, y = region.width * MORE / 2, region.height * MORE / 2
    left, top = max(0.0, region.left - x), max(0.0, region.top - y)
    return left, top, min(1.0, region.left + region.width + x), min(1.0, region.top + region.height + y)  # fmt: skip


def cut(image: Image.Image, profile: bytes | None, region: Region) -> bytes:
    """The picture of one face."""
    wide, high = image.size
    left, top, right, bottom = _around(region)
    x, y = min(wide - 1, round(left * wide)), min(high - 1, round(top * high))
    face = image.crop((x, y, max(x + 1, round(right * wide)), max(y + 1, round(bottom * high))))
    if max(face.size) > LONGEST:
        face.thumbnail((LONGEST, LONGEST), Image.Resampling.LANCZOS)
    out = BytesIO()
    pictures.in_srgb(face, profile).save(
        out, "JPEG", quality=QUALITY, optimize=True, icc_profile=pictures.srgb()
    )
    return out.getvalue()


def refresh(
    library: Library,
    *,
    workers: int | None = None,
    progress: Callable[[int, int, str], None] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> int:
    """Cut out the faces that have no picture yet or another one, remove the pictures that are no
    longer right, and say how many were cut. A photo that cannot be read has none: its thumbnail's
    state already says so."""
    faces = wanted(library)
    folder = library.faces
    before, there = _made_from(folder), _files(folder)
    right = {
        one.file
        for one in faces
        if before.get(one.file) == one.made_from
        and (one.file in there or (folder / one.file).is_file())
    }
    missing = [one for one in faces if one.file not in right]
    photos = [list(some) for _, some in groupby(missing, key=lambda one: one.path)]
    made = done = 0
    with Workers(workers) as pool:
        pool.expect(len(photos))
        for path, files in pool.in_order(
            lambda some: pool.do(_cut_all, library.root, folder, some), photos, cancelled
        ):
            right.update(files)
            made += len(files)
            done += 1
            if progress is not None:
                progress(done, len(photos), path)
    listed: dict[str, list[dict[str, Any]]] = {}
    for one in sorted(faces, key=lambda one: (one.person, -one.pixels, one.file)):
        if one.file in right:
            said = {"file": one.file, "photo": one.photo, "pixels": one.pixels}
            listed.setdefault(one.person, []).append({**said, "made_from": one.made_from})
    if listed or folder.is_dir():
        write_text(folder / LIST, json.dumps(listed, ensure_ascii=False, indent=1) + "\n")
    _tidy(folder, right)
    return made


def _cut_all(root: Path, folder: Path, faces: list[Face], tool: Exiftool) -> tuple[str, list[str]]:
    """Cut these faces out of their photo: its path, and the pictures made."""
    path = root / faces[0].path
    try:
        content = content_of(path) or ""
        # A large JPEG is read only as large as the smallest face needs it, which is much quicker.
        least = None if content == "raw" else max(map(_enough, faces))
        image, profile, _ = convert.picture(path, content, tool, least)
        for one in faces:
            write_bytes(folder / one.file, cut(image, profile, one.region))
    except (OSError, QfotoError):
        return faces[0].path, []
    return faces[0].path, [one.file for one in faces]


def _enough(face: Face) -> int:
    """How long the photo's longer side must be for the picture to be as large as it can be."""
    (wide, high), (left, top, right, bottom) = face.size, _around(face.region)
    longest = max((right - left) * wide, (bottom - top) * high)
    return math.ceil(max(wide, high) * LONGEST / max(longest, 1))


def _made_from(folder: Path) -> dict[str, str]:
    """What each picture was made from, by the list of the last time."""
    try:
        said = json.loads((folder / LIST).read_text("utf-8"))
        return {one["file"]: one.get("made_from", "") for some in said.values() for one in some}
    except (FileNotFoundError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def _files(folder: Path) -> dict[str, Path]:
    """Every picture there is, by its path from the folder."""
    found = {}
    for inside, _, files in os.walk(folder):
        for name in files:
            path = Path(inside, name)
            if path.suffix.lower() == ".jpg":
                found[unicodedata.normalize("NFC", path.relative_to(folder).as_posix())] = path
    return found


def _tidy(folder: Path, right: set[str]) -> None:
    """Remove the pictures that are not right, and the folders left empty."""
    spelled = {_key(file): file for file in right}
    for file, path in _files(folder).items():
        as_listed = spelled.get(_key(file))
        # (a disk may call it by an earlier spelling, in other capitals)
        if file not in right and not (as_listed and _same_file(folder / as_listed, path)):
            path.unlink(missing_ok=True)
    for inside, _, _ in os.walk(folder, topdown=False):
        if inside != str(folder) and not os.listdir(inside):
            os.rmdir(inside)


def _same_file(one: Path, other: Path) -> bool:
    try:
        return one.samefile(other)
    except FileNotFoundError:
        return False
