"""Handing the videos of a library to another program (`giving.py`)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from photo_family import photo_file, video_file

from qfoto import albums, commands
from qfoto.library import Library

pytestmark = pytest.mark.skipif(
    not (shutil.which("exiftool") and shutil.which("ffmpeg")),
    reason="exiftool or FFmpeg is missing",
)
SAYS = [
    "-XMP-iptcExt:PersonInImage=Ana Cruz", "-XMP-iptcExt:PersonInImage=Rui Prado", "-XMP-dc:Subject=boats",
    "-XMP-lr:HierarchicalSubject=Places|Lake House", "-XMP-dc:Description=Out on the lake", "-XMP-photoshop:City=Porto",
    "-XMP-photoshop:Country=Portugal", "-Keys:GPSCoordinates=41.15, -8.61, 12",
]  # fmt: skip


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A library with a Live Photo, a photo, and three videos: of one everything is known, one has an XMP
    file, one says nothing. There is an album of all, one of videos only, in a folder, and one of photos.
    """
    folder, root = tmp_path / "in", tmp_path / "library"
    photo_file(folder / "IMG_0001.JPG", "2023:07:04 18:30:05", "MARK", "+01:00")
    video_file(folder / "IMG_0001.MOV", "2023:07:04 18:30:04+01:00", mark="MARK")
    photo_file(folder / "IMG_0002.JPG", "2023:07:05 10:00:00")
    lake = video_file(folder / "lake.MOV", "2023:07:06 11:00:00+01:00")
    subprocess.run(["exiftool", "-q", "-m", "-overwrite_original", *SAYS, str(lake)], check=True)
    video_file(folder / "party.MOV", "2023:07:05 12:00:00+01:00", seconds=2)
    beside = ["-XMP-iptcExt:PersonInImage=Teo Cruz", "-o", str(folder / "party.MOV.xmp")]
    subprocess.run(["exiftool", "-q", *beside], check=True)
    video_file(folder / "nothing.avi", None, seconds=2)
    commands.take_in(root, folder, time_zone="Europe/Lisbon")
    with Library.open(root) as library, library.database as database:
        said = dict(
            database.execute(
                "SELECT coalesce(cx_date_taken, ''), photo_id FROM cx_photo WHERE clip_of IS NULL"
            ).fetchall()
        )
        party, lake_, beach = (
            said[f"2023-07-0{one}"] for one in ("5T12:00:00", "6T11:00:00", "5T10:00:00")
        )
        for number, parent, kind, name, holds in (
            (1, None, "album", "Summer", [lake_, beach, party]),
            (2, None, "folder", "Family", []),
            (3, 2, "album", "Films", [party, said[""]]),
            (4, None, "album", "Beach", [beach]),
        ):
            database.execute(
                "INSERT INTO cx_album VALUES (?, ?, ?, ?, ?, ?, NULL)",
                (number, parent, kind, name, number, f"2026-01-0{number}T00:00:00Z"),
            )
            database.executemany(
                "INSERT INTO cx_album_photo VALUES (?, ?, ?, '2026-01-01T00:00:00Z')",
                [(number, photo, order) for order, photo in enumerate(holds)],
            )
        albums.save(library)
    return root


def count(root: Path) -> tuple[int, int, int]:
    about = commands.about(root)
    return about.photos, about.videos, about.clips


def take_away(root: Path, paths: list[str]) -> None:
    for path in paths:
        for one in root.glob(f"{path[:-4].replace('[', '[[]')}*"):
            one.unlink()


def test_what_is_known_of_each_video(root: Path) -> None:
    found = commands.videos(root)
    party, lake, nothing = found.films
    assert (lake.people, lake.keywords) == (("Ana Cruz", "Rui Prado"), ("boats",))
    assert (lake.tags, lake.caption) == (("Places|Lake House",), "Out on the lake")
    assert (lake.taken, lake.offset) == ("2023-07-06T11:00:00", "+01:00")
    assert lake.place == "Porto, Portugal" and lake.position == (41.15, -8.61, 12.0)
    assert lake.path.startswith("2023/7 - July/(2023-07-06) 11-00-00") and lake.beside == ()
    assert lake.bytes == (root / lake.path).stat().st_size and len(lake.fingerprint) == 64
    assert party.people == ("Teo Cruz",) and party.beside == (f"{party.path}.xmp",)
    assert (nothing.taken, nothing.people, nothing.place, nothing.position) == (None, (), "", None)
    summer, films = found.albums
    assert (summer.name, summer.films, summer.photos) == ("Summer", (lake.path, party.path), 1)
    assert (films.name, films.folders, films.photos) == ("Films", ("Family",), 0)
    assert films.films == (party.path, nothing.path)


def test_only_those_that_went_are_forgotten(root: Path) -> None:
    party, lake, nothing = (one.path for one in commands.videos(root).films)
    assert commands.let_go(root, [party, lake, nothing]) == 0 and count(root) == (2, 3, 1)
    take_away(root, [party])
    commands.scan(root)  # (which marks it missing)
    assert commands.let_go(root, [party, lake]) == 1
    assert count(root) == (2, 2, 1)
    take_away(root, [lake, nothing])
    assert commands.let_go(root, [party, lake, nothing]) == 2
    assert count(root) == (2, 0, 1)
    assert commands.people(root) == [] and commands.videos(root).films == ()
    held = (root / ".qfoto/albums.yaml").read_text("utf-8")
    assert "Summer" in held and "Beach" in held and "Films" not in held  # (it had nothing else)
    assert len(list((root / ".qfoto/thumbs/large").rglob("*.jpg"))) == 2
    report = commands.scan(root)
    assert (report.added, report.missing, report.failed) == ([], [], [])


def test_an_undo_of_an_earlier_import_leaves_them_alone(root: Path, tmp_path: Path) -> None:
    kept, more = tmp_path / "kept", tmp_path / "more"
    photo_file(more / "IMG_0009.JPG", "2024:01:01 10:00:00")
    video_file(more / "VID_0010.MOV", "2024:01:02 10:00:00+00:00")
    commands.keep(root, kept)
    commands.take_in(root, more)
    commands.came_in(root, kept)
    paths = [one.path for one in commands.videos(root).films]
    assert len(paths) == 4 and count(root) == (3, 4, 1)
    away = tmp_path / "away"
    away.mkdir()
    for path in paths:
        shutil.move(root / path, away)
    assert commands.let_go(root, paths) == 4
    commands.take_videos(root, False)
    commands.put_back(root, kept)
    assert count(root) == (2, 0, 1) and len(list(away.iterdir())) == 4
    with Library.open(root, read_only=True) as library:
        assert library.config.videos is False
        assert library.database.execute("SELECT count(*) FROM cx_photo").fetchone() == (3,)
    assert "Films" not in (root / ".qfoto/albums.yaml").read_text("utf-8")
