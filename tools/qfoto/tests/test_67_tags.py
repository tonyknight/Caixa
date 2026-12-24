"""The 67 tags a photo library must not lose, each in its place (Schema, sections 7 and 10)."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from dump import Dump, dump
from photo_family import HERE, Family

from qfoto import intake, metadata
from qfoto.exiftool import Exiftool
from qfoto.library import Library
from qfoto.metadata import Reading, Tags

EXPECTED = HERE / "all tags.json"  # written by `python tests/test_67_tags.py`, and read by a person
PHOTOS = {
    "all": "Camera/IMG_0001.JPG",
    "only XMP": "Tags/only xmp.jpg",
    "with a sidecar": "Sidecars/DSC_0100.JPG",
}
VARIES = ("file_sha256", "original_sha256", "file_size_bytes", "file_modified_at")

EXIF = """Make Model SerialNumber LensModel DateTimeOriginal Software GPSAltitude GPSAltitudeRef
    GPSLatitude GPSLatitudeRef GPSLongitude GPSLongitudeRef"""
IPTC = """Caption-Abstract CatalogSets City Country-PrimaryLocationCode Country-PrimaryLocationName
    DateCreated Headline Keywords Province-State Source Sub-location TimeCreated"""
XMP = """photoshop:City photoshop:Country photoshop:State iptcCore:Location
    iptcExt:LocationCreated/City iptcExt:LocationCreated/CountryName
    iptcExt:LocationCreated/ProvinceState iptcExt:LocationCreated/Sublocation
    iptcExt:LocationCreated/CountryCode iptcCore:CountryCode dc:Subject exif:DateTimeOriginal
    xmp:CreateDate photoshop:DateCreated acdsee:DateTime exif:GPSLatitude exif:GPSLongitude
    exif:GPSAltitude exif:GPSAltitudeRef exif:GPSMapDatum exif:GPSVersionID acdsee:Caption
    photoshop:Headline xmp:CreatorTool mediapro:People iptcExt:PersonInImage lr:HierarchicalSubject
    mediapro:CatalogSets acdsee:Categories digiKam:TagsList microsoft:LastKeywordXMP
    mwg-rs:RegionInfo/AppliedToDimensions/W mwg-rs:RegionInfo/AppliedToDimensions/H
    mwg-rs:RegionInfo/AppliedToDimensions/Unit mwg-rs:RegionInfo/RegionList/Name
    mwg-rs:RegionInfo/RegionList/Type mwg-rs:RegionInfo/RegionList/Area/X
    mwg-rs:RegionInfo/RegionList/Area/Y mwg-rs:RegionInfo/RegionList/Area/W
    mwg-rs:RegionInfo/RegionList/Area/H mwg-rs:RegionInfo/RegionList/Area/Unit
    MP:RegionInfoMP/Regions/PersonDisplayName MP:RegionInfoMP/Regions/Rectangle"""
TAGS = [f"EXIF:{one}" for one in EXIF.split()] + [f"IPTC:{one}" for one in IPTC.split()]
TAGS += [f"XMP-{one}" for one in XMP.split()]


def rows_of(photo: Path, folder: Path) -> Dump:
    source = folder / "in"
    source.mkdir(parents=True)
    for file in photo.parent.glob(photo.stem + ".*"):
        shutil.copy2(file, source)
    with Library.create(folder / "library", time_zone="UTC") as library:
        [one] = intake.take_in(library, source).of("transferred")
        assert not one.reason
        return dump(library.database, without=VARIES)


@pytest.mark.parametrize("name", PHOTOS)
def test_each_photo_gives_the_expected_rows(family: Family, name: str, tmp_path: Path) -> None:
    expected = json.loads(EXPECTED.read_text("utf-8"))[name]
    assert rows_of(family[PHOTOS[name]], tmp_path) == expected


OTHER = {
    "EXIF:GPSAltitudeRef": "1", "EXIF:GPSLatitudeRef": "S", "EXIF:GPSLongitudeRef": "E",
    "IPTC:DateCreated": "2001:01:01", "IPTC:TimeCreated": "18:30:05+05:00", "XMP-exif:GPSAltitudeRef": "1",
    "XMP-acdsee:Categories": '<Categories><Category Assigned="1">Other</Category></Categories>',
    "XMP-MP:RegionInfoMP/Regions/Rectangle": "0.7, 0.7, 0.1, 0.1",
    "XMP-mwg-rs:RegionInfo/RegionList/Type": "Pet",
}  # fmt: skip


def another(tag: str, value: Any) -> Any:
    """A value like this one, and not this one."""
    if tag in OTHER:
        return OTHER[tag]
    if "Date" in tag.rsplit(":")[-1]:
        return "2001:01:01 01:01:01"
    if isinstance(value, list):
        return ["Other"]
    try:
        return str(float(value) + (5 if str(value).isdigit() else 0.125))
    except ValueError:
        return "Other"


@pytest.fixture(scope="module")
def said(family: Family) -> dict[str, Any]:
    with Exiftool() as tool:
        return tool.read([family[PHOTOS["all"]]])[0]


def read(said: dict[str, Any]) -> Reading:
    return metadata.read([Tags(said)], "photo", "UTC", "jpg")


@pytest.mark.parametrize("tag", TAGS)
def test_none_of_the_67_is_overlooked(said: dict[str, Any], tag: str) -> None:
    """With any one of them changed, the rows say something else: the new value, or a conflict."""
    assert len(TAGS) == 67
    changed = copy.deepcopy(said)
    name, *steps = tag.split("/")
    if name.startswith("EXIF:"):
        name = next(f"{g}:{name[5:]}" for g in metadata.EXIF_GROUPS if f"{g}:{name[5:]}" in said)
    holder, key = changed, name
    for step in steps:
        inside = holder[key]
        holder, key = inside[0] if isinstance(inside, list) else inside, step
    holder[key] = another(tag, holder[key])
    assert read(changed) != read(said)
    assert read(copy.deepcopy(said)) == read(said)


if __name__ == "__main__":
    import tempfile

    from photo_family import build

    with tempfile.TemporaryDirectory() as made:
        photos = build(Path(made) / "family")
        found = {name: rows_of(photos[file], Path(made) / name) for name, file in PHOTOS.items()}
    EXPECTED.write_text(json.dumps(found, indent=1, ensure_ascii=False) + "\n", "utf-8")
