"""What photos say, in the database's columns."""

from __future__ import annotations

from typing import Any

import pytest
from photo_family import Family

from qfoto.exiftool import Exiftool
from qfoto.metadata import Tags, date_taken, settled_date


def taken(tags: dict[str, Any], kind: str = "photo", sidecar: dict[str, Any] | None = None) -> Any:
    files = [Tags(tags)] + ([Tags(sidecar, sidecar=True)] if sidecar else [])
    found = settled_date(list(date_taken(files, kind, "America/New_York")))
    return found and (found.date.text, found.date.offset, found.tag, found.offset_tag)


def test_the_camera_s_date_comes_first() -> None:
    tags = {
        "XMP-xmp:CreateDate": "2001:01:01 00:00:00",
        "IPTC:DateCreated": "2002:02:02",
        "ExifIFD:CreateDate": "2003:03:03 03:03:03",
        "ExifIFD:DateTimeOriginal": "2004:04:04 04:04:04",
    }
    order = ["2004-04-04T04:04:04", "2003-03-03T03:03:03", "2002-02-02", "2001-01-01T00:00:00"]
    for expected, gone in zip(
        order, ["ExifIFD:DateTimeOriginal", "ExifIFD:CreateDate", "IPTC:DateCreated", ""]
    ):
        assert taken(tags)[0] == expected
        tags.pop(gone, None)
    assert (
        taken(
            {"ExifIFD:DateTimeOriginal": "0000:00:00 00:00:00", "XMP-photoshop:DateCreated": 1975}
        )[0]
        == "1975"
    )
    assert taken({"ExifIFD:DateTimeOriginal": "2023:02:30 12:00:00"}) is None


def test_a_fraction_and_an_offset_are_borrowed_from_the_same_second_only() -> None:
    day = "2023:07:04 18:30:05"
    tags = {"ExifIFD:DateTimeOriginal": day, "XMP-exif:DateTimeOriginal": f"{day}.25+02:00"}
    assert taken(tags) == (
        "2023-07-04T18:30:05.250",
        "+02:00",
        "EXIF:DateTimeOriginal",
        "XMP-exif:DateTimeOriginal",
    )
    tags["XMP-exif:DateTimeOriginal"] = "2023:07:04 18:30:06.25+02:00"
    assert taken(tags)[:2] == ("2023-07-04T18:30:05", None)
    tags |= {"ExifIFD:SubSecTimeOriginal": 5, "ExifIFD:OffsetTimeOriginal": "-03:00"}
    assert taken(tags) == (
        "2023-07-04T18:30:05.500",
        "-03:00",
        "EXIF:DateTimeOriginal",
        "EXIF:OffsetTimeOriginal",
    )


def test_iptc_s_zero_offset_is_believed_only_when_another_agrees() -> None:
    tags = {"IPTC:DateCreated": "2023:07:04", "IPTC:TimeCreated": "18:30:05+00:00"}
    assert taken(tags)[:2] == ("2023-07-04T18:30:05", None)
    tags["XMP-photoshop:DateCreated"] = "2023:07:04 18:30:05+00:00"
    assert taken(tags)[:2] == ("2023-07-04T18:30:05", "+00:00")
    tags["IPTC:TimeCreated"] = "18:30:05+01:00"
    assert taken(tags) == ("2023-07-04T18:30:05", "+01:00", "IPTC:DateCreated", "IPTC:TimeCreated")


def test_videos() -> None:
    utc = {"QuickTime:CreateDate": "2023:07:04 16:30:05+00:00"}
    assert taken(utc, "video")[:2] == ("2023-07-04T12:30:05", "-04:00")
    assert taken({**utc, "QuickTime:TimeZone": "+02:00"}, "video")[:2] == (
        "2023-07-04T18:30:05",
        "+02:00",
    )
    assert taken({**utc, "Keys:CreationDate": "2023:07:04 17:30:05+01:00"}, "video")[:2] == (
        "2023-07-04T17:30:05",
        "+01:00",
    )
    assert taken({"QuickTime:CreateDate": "0000:00:00 00:00:00"}, "video") is None


def test_a_sidecar_s_date_is_used_when_the_photo_has_none() -> None:
    beside = {"XMP-exif:DateTimeOriginal": "2017:09:11 14:00:00"}
    assert taken({}, sidecar=beside)[0] == "2017-09-11T14:00:00"
    assert taken({"XMP-photoshop:DateCreated": 1999}, sidecar=beside)[0] == "1999"


def test_the_family_s_dates(family: Family) -> None:
    entries = [
        p for p in family.photos if "cx_date_taken" in p.get("values", {}) and "sidecar" not in p
    ]
    entries = [p for p in entries if p["file"] not in family.without]
    with Exiftool() as tool:
        read = tool.read([family[p["file"]] for p in entries])
    for entry, tags in zip(entries, read):
        found = taken(tags, entry["values"].get("media_kind", "photo"))
        assert (found and found[0]) == entry["values"]["cx_date_taken"], entry["file"]
        if found and "cx_date_taken_utc_offset" in entry["values"]:
            assert found[1] == entry["values"]["cx_date_taken_utc_offset"], entry["file"]


@pytest.mark.parametrize("value", ["", None, []])
def test_a_blank_tag_is_none(value: object) -> None:
    assert Tags({"IFD0:Make": value}).get("EXIF:Make") is None
