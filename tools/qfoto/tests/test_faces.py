"""Pictures of the faces the photos name."""

from __future__ import annotations

import json
import shutil
from io import BytesIO
from pathlib import Path
from typing import Any, Iterator

import pytest
from photo_family import DARK, FACE, RED, SIZE, SKIN, Family

from PIL import Image

from qfoto import faces, intake
from qfoto.exiftool import Exiftool
from qfoto.library import Library
from qfoto.regions import Region


@pytest.fixture
def library(tmp_path: Path) -> Iterator[Library]:
    with Library.create(tmp_path / "library", time_zone="UTC") as opened:
        yield opened


def listed(library: Library) -> dict[str, list[dict[str, Any]]]:
    said: dict[str, list[dict[str, Any]]] = json.loads(
        (library.faces / faces.LIST).read_text("utf-8")
    )
    return said


def is_skin(pixel: object) -> bool:
    assert isinstance(pixel, tuple)
    return all(abs(a - b) < 30 for a, b in zip(pixel, SKIN))


def test_a_face_at_every_orientation_and_from_a_converted_photo(
    library: Library, family: Family
) -> None:
    names = [f"Faces/face {n}.jpg" for n in range(1, 9)] + [
        "Faces/turned.tif",
        "Camera/IMG_0003.HEIC",
    ]
    for name in names:
        assert intake.take_in(library, family[name]).of("transferred"), name
    assert faces.refresh(library) == 0  # each import has cut its own
    pictures = listed(library)["Ana Silva"]
    assert len(pictures) == 10 and list(listed(library)) == ["Ana Silva"]
    side = round(faces.SPACE * max(FACE[2] * SIZE[0], FACE[3] * SIZE[1]))
    for one in pictures:
        with Image.open(library.faces / one["file"]) as image:
            assert abs(image.width - side) <= 2 and image.width == image.height
            middle = image.width // 2
            assert is_skin(image.getpixel((middle, middle))), one
            assert not is_skin(image.getpixel((3, 3))), one
            for x, y, colour in ((0.395, 0.415, DARK), (0.595, 0.415, DARK), (0.5, 0.605, RED)):
                pixel = image.getpixel((round(x * image.width), round(y * image.width)))
                assert isinstance(pixel, tuple)  # both eyes, and the mouth below them
                assert all(abs(a - b) < 60 for a, b in zip(pixel, colour)), (one, x, y, pixel)
        with Exiftool() as tool:
            said = tool.read([library.faces / one["file"]])[0]
            assert {tag.split(":")[0] for tag in said} <= {"File", "Composite"}
    marks = {
        mark
        for (mark,) in library.database.execute(
            "SELECT substr(original_sha256, 1, 16) FROM cx_photo"
        )
    }
    assert {one["photo"] for one in pictures} == marks


def test_the_twelve_largest_for_each_name(library: Library, family: Family, tmp_path: Path) -> None:
    source = tmp_path / "in"
    source.mkdir()
    for number in range(14):
        shutil.copy2(family["Tags/only xmp.jpg"], source / f"{number:02}.jpg")
    with Exiftool() as tool:
        for number in range(14):
            size = 0.05 + 0.01 * number
            info = f"{{AppliedToDimensions={{W=640,H=480,Unit=pixel}},RegionList=[{{Area={{X=0.3,Y=0.4,W={size:.2f},H={size:.2f},Unit=normalized}},Name=Rosa,Type=Face}},{{Area={{X=0.5,Y=0.5,W=0.1,H=0.1,Unit=normalized}},Type=Face}}]}}"
            tool.write(
                ["-overwrite_original", f"-RegionInfo={info}", str(source / f"{number:02}.jpg")]
            )
    intake.take_in(library, source)
    assert faces.refresh(library) == 0
    assert list(listed(library)) == ["Rosa"]  # nobody is guessed for the other faces
    sizes = [one["pixels"] for one in listed(library)["Rosa"]]
    assert sizes == sorted(sizes, reverse=True) and min(sizes) == round(0.07 * 640)
    assert len(list(library.faces.glob("*.jpg"))) == 12


def test_what_is_gone_is_cut_again_and_what_is_not_listed_goes(
    library: Library, family: Family
) -> None:
    intake.take_in(library, family["Faces/face 6.jpg"])
    assert faces.refresh(library) == 0
    [picture] = library.faces.glob("*.jpg")
    before = picture.read_bytes()
    shutil.rmtree(library.faces)
    assert faces.refresh(library) == 1 and picture.read_bytes() == before
    (library.faces / "0123456789abcdef-1-2-3-4.jpg").write_bytes(b"x")
    faces.refresh(library)
    assert list(library.faces.glob("*.jpg")) == [picture]
    [(photo_id,)] = library.database.execute("SELECT photo_id FROM cx_photo")
    faces.forget(library, photo_id)
    assert not picture.exists() and faces.refresh(library) == 1
    with library.database:
        library.database.execute("UPDATE cx_photo SET trashed_at = '2026-01-01T00:00:00Z'")
    faces.refresh(library)
    assert listed(library) == {} and not picture.exists()


def test_a_photo_that_is_gone_or_broken_stops_nothing(library: Library, family: Family) -> None:
    for name in ("Faces/face 1.jpg", "Faces/face 2.jpg"):
        intake.take_in(library, family[name])
    (first,) = library.database.execute(
        "SELECT file_path FROM cx_photo ORDER BY photo_id"
    ).fetchone()
    (library.root / first).write_bytes(b"\xff\xd8\xffnothing")
    shutil.rmtree(library.faces)
    assert faces.refresh(library) == 1 and len(listed(library)["Ana Silva"]) == 1


def test_a_library_without_faces_has_no_folder_of_them(library: Library, family: Family) -> None:
    intake.take_in(library, family["Saved/drawing.webp"])
    assert faces.refresh(library) == 0 and not library.faces.exists()


def test_at_the_edge_the_square_moves_in() -> None:
    image = Image.new("RGB", (400, 300), "white")
    image.paste((255, 0, 0), (0, 0, 100, 100))
    data = faces.cut(image, None, Region(0.0, 0.0, 0.25, 1 / 3))
    with Image.open(BytesIO(data)) as face:
        assert face.size == (160, 160)
        assert face.getpixel((50, 50))[0] > 240 and face.getpixel((50, 50))[1] < 20  # type: ignore[index]
    with Image.open(BytesIO(faces.cut(image, None, Region(0, 0, 1, 1)))) as whole:
        assert whole.size == (300, 300)
