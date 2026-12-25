"""The made-up photos are what their list says."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest
from photo_family import FACE, SKIN, Family, build
from PIL import Image, ImageOps

# The 67 tags a photo library must not lose (Schema, section 7), as exiftool names them.
TAGS = {
    "EXIF": "Make Model SerialNumber LensModel DateTimeOriginal GPSAltitude GPSAltitudeRef GPSLatitude"
    " GPSLatitudeRef GPSLongitude GPSLongitudeRef Software",
    "IPTC": "Caption-Abstract CatalogSets City Country-PrimaryLocationCode Country-PrimaryLocationName"
    " DateCreated Headline Keywords Province-State Source Sub-location TimeCreated",
    "XMP": "City Country State Location LocationCreatedCity LocationCreatedCountryName"
    " LocationCreatedProvinceState LocationCreatedSublocation LocationCreatedCountryCode CountryCode"
    " Subject DateTimeOriginal CreateDate DateCreated DateTime GPSLatitude GPSLongitude GPSAltitude"
    " GPSAltitudeRef GPSMapDatum GPSVersionID Caption Headline CreatorTool People PersonInImage"
    " HierarchicalSubject CatalogSets Categories TagsList LastKeywordXMP RegionAppliedToDimensionsW"
    " RegionAppliedToDimensionsH RegionAppliedToDimensionsUnit RegionName RegionType RegionAreaX"
    " RegionAreaY RegionAreaW RegionAreaH RegionAreaUnit RegionPersonDisplayName RegionRectangle",
}


def test_every_photo_of_the_list_is_there(family: Family) -> None:
    there = {str(p.relative_to(family.folder)) for p in family.folder.rglob("*") if p.is_file()}
    listed = {p["file"] for p in family.photos if p["file"] not in family.without}
    assert there == listed | {p["sidecar"]["name"] for p in family.photos if "sidecar" in p}
    kinds = {Path(name).suffix.lower() for name in listed}
    assert kinds >= {".jpg", ".heic", ".png", ".webp", ".gif", ".tif", ".dng"}


def test_one_photo_has_all_67_tags(family: Family) -> None:
    assert sum(len(names.split()) for names in TAGS.values()) == 67
    ran = subprocess.run(
        ["exiftool", "-j", "-G0", "-n", str(family["Camera/IMG_0001.JPG"])],
        capture_output=True,
        check=True,
    )
    has = set(json.loads(ran.stdout)[0])
    assert [
        f"{group}:{tag}"
        for group, names in TAGS.items()
        for tag in names.split()
        if f"{group}:{tag}" not in has
    ] == []


@pytest.mark.parametrize(
    "name",
    [f"Faces/face {n}.jpg" for n in range(1, 9)] + ["Faces/turned.tif", "Camera/IMG_0003.HEIC"],
)
def test_a_turned_photo_shows_its_face_in_the_same_place(family: Family, name: str) -> None:
    if name.endswith("HEIC"):
        import pi_heif

        pi_heif.register_heif_opener()
    with Image.open(family[name]) as image:
        shown = ImageOps.exif_transpose(image).convert("RGB")
    assert shown.size == (640, 480)
    found = shown.getpixel((round(FACE[0] * 640), round(FACE[1] * 480)))
    assert isinstance(found, tuple) and all(abs(a - b) < 12 for a, b in zip(found, SKIN))


def test_the_same_script_gives_the_same_photos(family: Family, tmp_path: Path) -> None:
    def marks(folder: Path) -> dict[str, str]:
        files = [p for p in folder.rglob("*") if p.is_file()]
        return {
            str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files
        }

    assert marks(build(tmp_path).folder) == marks(family.folder)
