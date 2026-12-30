"""What photos say, in the database's columns."""

from __future__ import annotations

import sqlite3
from typing import Any

import pytest
from photo_family import Family

from qfoto import schema
from qfoto.exiftool import Exiftool
from qfoto.metadata import Reading, Source, Tags, date_taken, read, settled_date, sources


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


def test_a_video_s_clock_that_was_never_set_says_nothing() -> None:
    """It counts from the beginning of 1904, and some cameras go on from there when they are switched on."""
    for clock in ("1904:01:01 00:00:00+00:00", "1904:01:09 11:12:13+00:00"):
        never = {"QuickTime:CreateDate": clock}
        assert taken(never, "video") is None
        assert taken({**never, "QuickTime:TimeZone": "-05:00"}, "video") is None
        later = {**never, "XMP-exif:DateTimeOriginal": "2003:05:06 07:08:09"}
        assert taken(later, "video")[0] == "2003-05-06T07:08:09"
    # An old film that somebody gave its date, and a photo of a very old one, are believed.
    assert taken({"QuickTime:CreateDate": "1965:07:04 16:30:05+00:00"}, "video")[0][:4] == "1965"
    assert taken({"Keys:CreationDate": "1904:05:01 12:00:00+00:00"}, "video")[0][:4] == "1904"
    assert taken({"ExifIFD:DateTimeOriginal": "1904:05:01 12:00:00"})[0][:4] == "1904"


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


# --- everything else ---


def reading(photo: dict[str, Any], *beside: dict[str, Any], extension: str = "jpg") -> Reading:
    files = [Tags(photo), *(Tags(one, sidecar=True) for one in beside)]
    return read(files, "photo", "UTC", extension)


def test_every_column_has_its_sources() -> None:
    database = sqlite3.connect(":memory:")
    schema.migrate(database)
    columns = {name for _, name, *_ in database.execute("PRAGMA table_xinfo(cx_photo)")}
    assert set(sources()["columns"]) == {name for name in columns if name.startswith("cx_")}
    assert set(sources()["many"]) == {"cx_keyword", "cx_person", "cx_face_region", "cx_tag"}


def test_xmp_then_iptc_then_exif_and_what_disagrees_is_kept() -> None:
    said = {
        "XMP-dc:Description": " By the river ",
        "IPTC:Caption-Abstract": "By the river",
        "XMP-acdsee:Caption": "Something else",
        "IFD0:ImageDescription": "OLYMPUS DIGITAL CAMERA",
        "ExifIFD:UserComment": "   ",
    }
    found = reading(said)
    assert found.values == {"cx_caption": "By the river"}
    assert found.sources == {"cx_caption": Source("XMP-dc:Description")}
    assert found.conflicts == [("cx_caption", Source("XMP-acdsee:Caption"), "Something else")]
    del said["XMP-dc:Description"], said["IPTC:Caption-Abstract"], said["XMP-acdsee:Caption"]
    assert reading(said).values == {}


def test_iptc_changed_after_xmp_was_written_comes_first() -> None:
    said = {"XMP-photoshop:City": "Lisbon", "IPTC:City": "Porto", "Photoshop:IPTCDigest": "aa"}
    assert reading({**said, "File:CurrentIPTCDigest": "aa"}).values["cx_city"] == "Lisbon"
    stale = reading({**said, "File:CurrentIPTCDigest": "bb"})
    assert stale.values["cx_city"] == "Porto"
    assert stale.conflicts == [("cx_city", Source("XMP-photoshop:City"), "Lisbon")]


def test_a_sidecar_comes_last_unless_the_photo_cannot_be_written() -> None:
    photo = {"XMP-dc:Description": "in", "IFD0:Make": "Canon", "IPTC:City": "Porto"}
    beside = {
        "XMP-dc:Description": "beside",
        "XMP-tiff:Make": "Nikon",
        "XMP-photoshop:City": "Faro",
    }
    jpeg = reading(photo, beside)
    assert (jpeg.values["cx_caption"], jpeg.values["cx_camera_make"]) == ("in", "Canon")
    assert ("cx_caption", Source("XMP-dc:Description", True), "beside") in jpeg.conflicts
    other = reading(photo, beside, extension=".AVI")
    assert (other.values["cx_caption"], other.values["cx_camera_make"]) == ("beside", "Nikon")
    assert other.sources["cx_caption"] == Source("XMP-dc:Description", True)
    # Its own date still counts before one beside it.
    dated = {"ExifIFD:DateTimeOriginal": "2020:01:01 00:00:00"}
    moved = {"XMP-exif:DateTimeOriginal": "2021:01:01 00:00:00"}
    assert reading(dated, moved, extension="avi").values["cx_date_taken"] == "2020-01-01T00:00:00"


def test_a_field_of_a_structure() -> None:
    place = {"City": "Lisbon", "Sublocation": "Bel\u00e9m Tower", "CountryCode": "prt"}
    for said in (place, [place], [{"CountryName": ""}, place]):
        found = reading({"XMP-iptcExt:LocationCreated": said, "XMP-photoshop:City": "Lisboa"})
        assert found.values["cx_city"] == "Lisbon" and found.values["cx_country_code"] == "PRT"
        assert found.sources["cx_sublocation"].tag == "XMP-iptcExt:LocationCreatedSublocation"
        assert found.conflicts == [("cx_city", Source("XMP-photoshop:City"), "Lisboa")]


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ({"GPS:GPSLatitude": "38.7", "GPS:GPSLatitudeRef": "S", "GPS:GPSLongitude": "9.1", "GPS:GPSLongitudeRef": "W"}, (-38.7, -9.1)),
        ({"XMP-exif:GPSLatitude": "38,43.338N", "XMP-exif:GPSLongitude": "9,8.358W"}, (38.7223, -9.1393)),
        ({"XMP-exif:GPSLatitude": "38.7", "XMP-exif:GPSLongitude": "-9.1"}, (38.7, -9.1)),
        ({"Keys:GPSCoordinates": "38.7 -9.1 12.5"}, (38.7, -9.1)),
        ({"XMP-exif:GPSLatitude": "0", "XMP-exif:GPSLongitude": "0"}, None),
        ({"GPS:GPSLatitude": "38.7", "GPS:GPSLatitudeRef": "N"}, None),
        ({"XMP-exif:GPSLatitude": "91", "XMP-exif:GPSLongitude": "9"}, None),
        ({"XMP-exif:GPSLatitude": "nan", "XMP-exif:GPSLongitude": "9"}, None),
        # Half a position never lends the other half.
        ({"XMP-exif:GPSLatitude": "1", "GPS:GPSLatitude": "38.7", "GPS:GPSLongitude": "9.1"}, (38.7, 9.1)),
    ],
)  # fmt: skip
def test_positions(said: dict[str, Any], expected: tuple[float, float] | None) -> None:
    values = reading(said).values
    if expected is None:
        assert "cx_latitude" not in values and "cx_longitude" not in values
    else:
        assert (values["cx_latitude"], values["cx_longitude"]) == pytest.approx(expected, abs=1e-6)


def test_numbers() -> None:
    said = {
        "GPS:GPSAltitude": "67", "GPS:GPSAltitudeRef": "1", "XMP-exif:GPSVersionID": "2 3 0 0",
        "ExifIFD:FNumber": "1.8", "XMP-exif:FNumber": "1.8001", "ExifIFD:ExposureTime": "0",
        "XMP-exif:ISO": ["400", "0"], "ExifIFD:ISO": "800", "ExifIFD:SerialNumber": "0123.50",
    }  # fmt: skip
    found = reading(said)
    assert found.values == {
        "cx_altitude_meters": -67.0, "cx_gps_version": "2.3.0.0", "cx_aperture": 1.8001,
        "cx_iso": 400, "cx_camera_serial_number": "0123.50",
    }  # fmt: skip
    assert found.conflicts == [("cx_iso", Source("EXIF:ISO"), "800")]


def test_dates_that_disagree_are_kept_and_less_exact_ones_are_not() -> None:
    said = {
        "ExifIFD:DateTimeOriginal": "2023:07:04 18:30:05",
        "ExifIFD:OffsetTimeOriginal": "+01:00",
        "IPTC:DateCreated": "2023:07:04",
        "XMP-exif:DateTimeOriginal": "2023:07:04 18:30:05.25+02:00",
        "XMP-xmp:CreateDate": "2023:07:05 10:00:00",
    }
    found = reading(said)
    assert found.values == {
        "cx_date_taken": "2023-07-04T18:30:05.250",
        "cx_date_taken_precision": "subsecond",
        "cx_date_taken_utc_offset": "+01:00",
    }
    assert found.sources["cx_date_taken_utc_offset"] == Source("EXIF:OffsetTimeOriginal")
    assert found.conflicts == [
        ("cx_date_taken_utc_offset", Source("XMP-exif:DateTimeOriginal"), "+02:00"),
        ("cx_date_taken", Source("XMP-xmp:CreateDate"), "2023-07-05T10:00:00"),
    ]


def test_the_size_is_the_one_that_is_seen() -> None:
    said = {"Composite:ImageSize": "4032 3024", "IFD0:Orientation": "6"}
    values = reading(said).values
    assert (values["cx_width"], values["cx_height"], values["cx_orientation"]) == (3024, 4032, 6)
    video = read([Tags({**said, "Composite:Rotation": "90"})], "video", "UTC", "mov").values
    assert (video["cx_width"], video["cx_height"]) == (3024, 4032)


def test_keywords_and_people_are_put_together() -> None:
    said = {
        "XMP-dc:Subject": ["river", " Smith, John ", "2023"],
        "IPTC:Keywords": ["river", "River", "Smith, John"],
        "XMP-iptcExt:PersonInImage": ["Ana", "Rosa"],
        "XMP-mediapro:People": "Rosa",
        "XMP-mwg-rs:RegionInfo": {
            "RegionList": [
                {
                    "Name": "Ana Silva",
                    "Type": "Face",
                    "Area": {"X": "0.5", "Y": "0.5", "W": "0.2", "H": "0.2"},
                },
                {
                    "Name": "Rex",
                    "Type": "Pet",
                    "Area": {"X": "0.2", "Y": "0.2", "W": "0.1", "H": "0.1"},
                },
            ]
        },
    }
    found = reading(said, {"XMP-dc:Subject": "harvest"})
    assert found.keywords == ["river", "Smith, John", "2023", "harvest", "River"]
    assert found.people == [
        ("Ana", "iptc_person_in_image"),
        ("Rosa", "iptc_person_in_image"),
        ("Rosa", "media_pro_people"),
        ("Ana Silva", "face_region"),
    ]
    assert [(one.kind, one.name) for one in found.regions] == [
        ("face", "Ana Silva"),
        ("pet", "Rex"),
    ]


def test_iptc_catalog_sets_count_only_without_the_xmp_ones() -> None:
    iptc = {"IPTC:CatalogSets": ["Events|Summer", "Events|Winter"]}
    assert [(t.path, t.scheme) for t in reading(iptc).tags] == [
        ("Events|Summer", "iptc_catalog_sets"),
        ("Events|Winter", "iptc_catalog_sets"),
    ]
    both = reading({**iptc, "XMP-mediapro:CatalogSets": ["Events|Summer"]})
    assert [(t.path, t.scheme) for t in both.tags] == [("Events|Summer", "media_pro")]
    assert both.conflicts == [
        ("cx_tag", Source("IPTC:CatalogSets"), "Events|Summer; Events|Winter")
    ]


def test_two_programs_regions() -> None:
    area = {"X": "0.5", "Y": "0.5", "W": "0.2", "H": "0.2", "Unit": "normalized"}
    mwg = {"RegionList": [{"Name": "Ana", "Type": "Face", "Area": area}]}
    microsoft = {
        "Regions": [
            {"Rectangle": "0.4, 0.405, 0.2, 0.2", "PersonDisplayName": "Ana"},
            {"Rectangle": "0.1, 0.1, 0.2, 0.2", "PersonDisplayName": "Rosa"},
        ]
    }
    found = reading({"XMP-mwg-rs:RegionInfo": mwg, "XMP-MP:RegionInfoMP": microsoft})
    assert [(one.scheme, one.name) for one in found.regions] == [("mwg", "Ana")]
    assert found.conflicts == [
        ("cx_face_region", Source("XMP-MP:RegionInfoMP"), "Rosa: 0.1, 0.1, 0.2, 0.2")
    ]
    assert [one.scheme for one in reading({"XMP-MP:RegionInfoMP": microsoft}).regions] == [
        "microsoft"
    ] * 2
    area["Unit"] = "pixel"
    strange = reading({"XMP-mwg-rs:RegionInfo": mwg})
    assert not strange.regions and strange.error == "left out: a region measured in pixel"
    assert not strange.unreadable


def test_the_family_s_values(family: Family) -> None:
    """Every value the family's list gives, and the same faces at every orientation."""
    entries = [p for p in family.photos if p["becomes"] and p["file"] not in family.without]
    with Exiftool() as tool:
        for entry in entries:
            files = [family[entry["file"]]]
            if "sidecar" in entry:
                files.append(family[entry["sidecar"]["name"]])
            said = [Tags(one, sidecar=n > 0) for n, one in enumerate(tool.read(files))]
            expected = dict(entry.get("values", {}))
            media = expected.pop("media_kind", "photo")
            found = read(said, media, "America/New_York", files[0].suffix)
            for column, value in expected.items():
                got = found.values.get(column)
                same = got == pytest.approx(value) if isinstance(value, float) else got == value
                assert same, (entry["file"], column, got, value)
            assert (
                "cx_width" in found.values or "Broken" in entry["file"] or media == "video"
            ), entry
            for column in found.values:
                assert column in found.sources, (entry["file"], column)
