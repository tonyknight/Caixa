"""What is written in a video, and where it stands."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from video_family import BUYER, HOME, MUSIC, Family, Made, by_ffmpeg, film

from qvideo import film as films
from qvideo import metadata
from qvideo.exiftool import Exiftool
from qvideo.metadata import Tags, Written, asked, sources, understood

SCHEMA = Path(__file__).resolve().parents[1] / "docs" / "(2026-12-29) qvideo Schema.md"


@pytest.fixture(scope="module")
def said(family: Family) -> dict[str, Written]:
    """What every made-up video says, by its path."""
    home = [family.home / made.path for made in HOME]
    music = [family.music / made.path for made in MUSIC]
    with Exiftool() as exiftool:
        found = metadata.read(exiftool, home, "day", "Europe/Lisbon", {family.home / "boat.mov": family.home / "boat.xmp"})  # fmt: skip
        found += metadata.read(exiftool, music, "artist", "UTC")
    return {made.path: one for made, one in zip(HOME + MUSIC, found)}


def first(written: Written, column: str) -> Any:
    return written.values[column][0].value if column in written.values else None


INSIDE = [made for made in HOME if not made.left and "tags" not in made.gives and "date" in made.gives and "tape" not in made.path]  # fmt: skip


@pytest.mark.parametrize("made", INSIDE, ids=lambda made: made.path)
def test_when_who_and_where(said: dict[str, Written], made: Made) -> None:
    written, gives = said[made.path], made.gives
    date = written.dates[0].value
    assert (date.whole[:10], date.whole[11:], date.offset) == (gives["date"], gives["time"], gives.get("offset"))  # fmt: skip
    assert [one.name for one in written.tags if one.said_as == "person"] == gives.get("people", [])
    assert [one.name for one in written.tags if one.said_as == "subject"] == gives.get("subjects", [])  # fmt: skip
    assert first(written, "cx_caption") == gives.get("caption")
    if "place" in gives:
        assert written.values["position"][0].value == (*gives["place"], 12)
        assert first(written, "camera") == ("Pocket", gives["camera"])
        assert written.values["camera"][0].source == "Keys:Model"


def test_the_levels_above_a_nested_tag_are_kept(said: dict[str, Written]) -> None:
    [ana, *_] = said["regatta.mp4"].tags
    assert (ana.name, ana.said_as, ana.category) == ("Ana Cruz", "person", "People|Family")


def test_the_file_beside_it_comes_first(said: dict[str, Written]) -> None:
    boat = said["boat.mov"]
    assert boat.dates[0].source == "beside: XMP-exif:DateTimeOriginal"
    assert boat.tags[0].source == "beside: XMP-iptcExt:PersonInImage"


def test_a_clip_and_its_photo_have_the_same_mark(said: dict[str, Written]) -> None:
    assert said["phone/IMG_2001.MOV"].mark == "AAAA1111-0000-4000-8000-000000000001"


def test_what_a_shop_wrote_about_the_buyer_is_never_read(
    family: Family, said: dict[str, Written]
) -> None:
    bought = said["bought.m4v"]
    assert (first(bought, "artist"), first(bought, "cx_title"), first(bought, "cx_date"), first(bought, "genre")) == (["Marta Quill"], "Paper Boats", "2006-03-14", ["Folk"])  # fmt: skip
    assert BUYER.encode() in (family.music / "bought.m4v").read_bytes()
    with Exiftool() as exiftool:
        for centre in ("artist", "day"):
            [read] = exiftool.read([family.music / "bought.m4v"], asked(centre))
            assert BUYER not in str(read) and "A Buyer" not in str(read)
    looked = films.look(family.music / "bought.m4v")
    assert looked is not None and BUYER not in str(looked)


def test_without_exiftool_a_music_video_says_the_same(family: Family) -> None:
    looked = films.look(family.music / "bought.m4v")
    assert looked is not None
    written = metadata.by_ffmpeg(looked.tags, looked.container)
    assert (first(written, "artist"), first(written, "cx_title"), first(written, "genre")) == (["Marta Quill"], "Paper Boats", ["Folk"])  # fmt: skip
    assert str(first(written, "cx_date")).startswith("2006-03-14")


def test_what_matroska_says(tmp_path: Path) -> None:
    path = tmp_path / "one.mkv"
    film(path, "avc", 60)
    by_ffmpeg(title="Amber", ARTIST="Marta Quill", DATE_RELEASED="1991-02-03", GENRE="Folk; Jazz")(path)  # fmt: skip
    with Exiftool() as exiftool:
        [written] = metadata.read(exiftool, [path], "artist", "UTC")
    assert [first(written, name) for name in ("artist", "cx_title", "cx_date", "genre")] == [["Marta Quill"], "Amber", "1991-02-03", ["Folk", "Jazz"]]  # fmt: skip


def test_a_tape_says_when_it_was_copied(said: dict[str, Written]) -> None:
    [date] = said["tapes/1994/tape 3.avi"].dates
    assert (date.value.whole, date.source) == ("2009-02-01", "RIFF:DateCreated")


# --- What is only written so in files of others ------------------------------------------------------


def home(**read: Any) -> Written:
    return understood([Tags({name.replace("__", ":").replace("_", "-", 1) if "XMP" in name else name.replace("__", ":"): value for name, value in read.items()})], "day", "Europe/Lisbon")  # fmt: skip


def test_dates_that_no_camera_took() -> None:
    assert not home(QuickTime__CreateDate="1904:01:01 00:00:00+00:00").dates
    assert not home(QuickTime__CreateDate="0000:00:00 00:00:00").dates
    assert not home(Keys__CreationDate="2199:01:01 00:00:00+00:00").dates


def test_a_time_in_utc_is_told_as_the_clock_where_it_was_taken() -> None:
    summer = home(QuickTime__CreateDate="2023:07:06 23:30:00+00:00").dates[0].value
    assert (summer.whole, summer.offset) == ("2023-07-07T00:30:00", "+01:00")
    own = home(QuickTime__CreateDate="2023:07:06 23:30:00+00:00", QuickTime__TimeZone="+09:00")
    assert own.dates[0].value.whole == "2023-07-07T08:30:00"
    camcorder = home(H264__DateTimeOriginal="2009:08:07 11:12:13+01:00")
    assert camcorder.dates[0].value.whole == "2009-08-07T11:12:13"


def test_who_is_who_in_nested_tags() -> None:
    written = home(
        XMP_lr__HierarchicalSubject=["Family|Rui Prado", "Places|Portugal|Porto", "sailing"],
        XMP_dc__Subject=["Family", "Rui Prado", "Portugal", "Porto", "Places", "sailing", "wind"],
        XMP_digiKam__TagsList=["Pessoas/Ana Cruz"],
    )
    assert [(one.name, one.said_as, one.category) for one in written.tags] == [
        ("Rui Prado", "person", "Family"), ("Ana Cruz", "person", "Pessoas"), ("Porto", "subject", "Places|Portugal"),
        ("sailing", "subject", None), ("wind", "subject", None),
    ]  # fmt: skip


def test_faces_that_somebody_marked() -> None:
    written = home(
        **{"XMP_mwg-rs__RegionInfo": {"RegionList": [{"Name": "Ana Cruz", "Type": "Face"}, {"Name": "Rex", "Type": "Pet"}, {"Type": "Face"}]}},
        XMP_MP__RegionInfoMP={"Regions": [{"PersonDisplayName": "Rui Prado"}]},
    )  # fmt: skip
    assert [(one.name, one.said_as) for one in written.tags] == [("Ana Cruz", "person"), ("Rui Prado", "person")]  # fmt: skip


def test_where_it_was() -> None:
    written = home(
        **{"XMP_exif__GPSLatitude": "41.15", "XMP_exif__GPSLongitude": "-8.61", "XMP_exif__GPSAltitude": "12", "XMP_exif__GPSAltitudeRef": "1"},
        XMP_photoshop__City="Porto", XMP_photoshop__Country="Portugal", XMP_xmp__Rating="4",
    )  # fmt: skip
    assert first(written, "position") == (41.15, -8.61, -12)
    assert first(written, "cx_place") == "Porto, Portugal"
    assert first(written, "cx_stars") == 4
    assert not home(Keys__GPSCoordinates="0 0 0").values


def test_the_table_is_what_the_schema_says() -> None:
    part = SCHEMA.read_text("utf-8").split("## 5. Where a value comes from")[1].split("## 6. ")[0]
    told = set(re.findall(r"`([A-Za-z0-9-]+:[A-Za-z]+)`", part.split("**Never read")[0]))
    help_only = {"XMP-exif:GPSAltitude", "XMP-exif:GPSAltitudeRef", "QuickTime:TimeZone", "EXIF:OffsetTimeOriginal", sources()["mark"]}  # fmt: skip
    assert told == {*asked("artist"), *asked("day")} - help_only
