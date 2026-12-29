"""A folder of made-up photos and videos, as a phone or a camera fills it, and a photo library of a box from before there was a place
for videos.

A Live Photo with its clip; two photos, of which one has the name of a video that is no clip of it; and four videos: of `lake.MOV` everything
is known, `party.MOV` has an XMP file, `IMG_0003.MOV` says when it was, and `nothing.avi` says nothing.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from photo_family import photo_file, video_file

VIDEOS = ("IMG_0003.MOV", "lake.MOV", "nothing.avi", "party.MOV")
SAYS = [
    "-XMP-iptcExt:PersonInImage=Ana Cruz", "-XMP-iptcExt:PersonInImage=Rui Prado", "-XMP-dc:Subject=boats",
    "-XMP-lr:HierarchicalSubject=Places|Lake House", "-XMP-dc:Description=Out on the lake", "-XMP-photoshop:City=Porto",
    "-XMP-photoshop:Country=Portugal", "-Keys:GPSCoordinates=41.15, -8.61, 12",
]  # fmt: skip


def available() -> bool:
    return bool(shutil.which("exiftool") and shutil.which("ffmpeg"))


def build(folder: Path) -> Path:
    photo_file(folder / "IMG_0001.JPG", "2023:07:04 18:30:05", "MARK", "+01:00")
    video_file(folder / "IMG_0001.MOV", "2023:07:04 18:30:04+01:00", mark="MARK")
    photo_file(folder / "IMG_0002.JPG", "2023:07:05 10:00:00")
    _tell(folder / "IMG_0002.JPG", "-overwrite_original", "-XMP-iptcExt:PersonInImage=Ana Cruz")
    photo_file(folder / "IMG_0003.JPG", "2023:07:05 11:00:00")
    video_file(folder / "IMG_0003.MOV", "2023:07:05 12:30:00+01:00", seconds=4)
    lake = video_file(folder / "trip/lake.MOV", "2023:07:06 11:00:00+01:00", seconds=2)
    _tell(lake, "-overwrite_original", *SAYS)
    party = video_file(folder / "trip/party.MOV", "2023:08:05 12:00:00+01:00", seconds=2)
    subprocess.run(["exiftool", "-q", "-XMP-iptcExt:PersonInImage=Teo Cruz", "-o", f"{party}.xmp"], check=True)  # fmt: skip
    video_file(folder / "nothing.avi", None, seconds=2)
    return folder


def _tell(file: Path, *said: str) -> None:
    subprocess.run(["exiftool", "-q", "-m", *said, str(file)], check=True)


def library(root: Path, folder: Path, whole: bool = False) -> Path:
    """The photo library in `root` with this folder in it, its videos too, and with albums: `Summer` has a photo between two videos,
    `Family / Films` has only videos, `Beach` only a photo."""
    from qfoto import album_changes, commands
    from qfoto.library import Library

    commands.take_in(root, folder, time_zone="Europe/Lisbon")
    with Library.open(root) as here:
        number = dict(
            here.database.execute(
                "SELECT coalesce(cx_date_taken, ''), photo_id FROM cx_photo WHERE clip_of IS NULL"
            ).fetchall()
        )
        lake, party, beach = number["2023-07-06T11:00:00"], number["2023-08-05T12:00:00"], number["2023-07-05T10:00:00"]  # fmt: skip
        album_changes.make(here, "album", "Summer", photos=[party, beach, lake], about="By the water")  # fmt: skip
        _, family = album_changes.make(here, "folder", "Family")
        album_changes.make(here, "album", "Films", photos=[lake, number[""]], folder=family)
        album_changes.make(here, "album", "Beach", photos=[beach])
    return root


__all__ = ["VIDEOS", "available", "build", "library"]
