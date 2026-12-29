"""A Live Photo and its clip (`live.py`)."""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

import pytest
from photo_family import photo_file, video_file

from qfoto import commands, live, schema
from qfoto.library import Library
from qfoto.live import Said, alike

pytestmark = pytest.mark.skipif(
    not (shutil.which("exiftool") and shutil.which("ffmpeg")),
    reason="exiftool or FFmpeg is missing",
)
MARK = "0B4E6F5C-1111-4222-8333-ABCDEF012345"
TAKEN, CLIPPED = "2023:07:04 18:30:05", "2023:07:04 18:30:04+01:00"


def pairs(root: Path) -> dict[str, str]:
    """The original name of each clip's file is lost, so: by when it was taken, and its photo's path."""
    with Library.open(root, read_only=True) as library:
        return dict(
            library.database.execute(
                "SELECT clip.file_path, photo.file_path FROM cx_photo AS clip"
                " JOIN cx_photo AS photo ON photo.photo_id = clip.clip_of"
            ).fetchall()
        )


def count(root: Path) -> tuple[int, int, int]:
    about = commands.about(root)
    return about.photos, about.videos, about.clips


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """One Live Photo with the phone's mark, whose names are unlike; one that lost it; and a video."""
    folder = tmp_path / "in"
    photo_file(folder / "IMG_0001.JPG", TAKEN, MARK, "+01:00")
    video_file(folder / "clip of it.MOV", CLIPPED, mark=MARK)
    photo_file(folder / "IMG_0002.JPG", "2023:07:05 10:00:00")
    video_file(folder / "img_0002.mov", "2023:07:05 10:00:02")
    video_file(folder / "VID_0003.MOV", "2023:07:05 11:00:00+01:00", seconds=2)
    return folder


# --- the rule ---


def said(
    mark: str | None = None,
    taken: str | None = "2023-07-04T18:30:05",
    offset: str | None = None,
    seconds: float | None = None,
) -> Said:
    return Said(1, mark, taken, offset, seconds)


@pytest.mark.parametrize(
    "photo, clip, together",
    [
        (said(), said(seconds=3), True),
        (
            said(taken="2023-07-04T18:30:05.120"),
            said(taken="2023-07-04T18:30:01.5", seconds=4),
            True,
        ),
        (said(), said(seconds=4.1), False),  # too long
        (said(), said(), False),  # nobody knows how long
        (said(), said(taken="2023-07-04T18:30:10", seconds=3), False),  # another time
        (
            said(taken="2023-07-04"),
            said(taken="2023-07-04", seconds=3),
            False,
        ),  # only the day is known
        (said(taken=None), said(seconds=3), False),
        (
            said(offset="+01:00"),
            said(taken="2023-07-04T17:30:05", offset="+00:00", seconds=3),
            True,
        ),
        (said(offset="+01:00"), said(offset="-04:30", seconds=3), False),
        (said(mark="a"), said(mark="a", taken=None, seconds=9), True),
        (said(mark="a"), said(mark="b", seconds=3), False),  # they say it themselves
        (said(), said(mark="b", seconds=3), True),  # the photo has lost it
    ],
)
def test_one_name_is_not_enough(photo: Said, clip: Said, together: bool) -> None:
    assert alike(photo, clip) is together


# --- coming in ---


def test_a_clip_comes_in_with_its_photo(tmp_path: Path, source: Path) -> None:
    root = tmp_path / "library"
    result = commands.take_in(root, source, time_zone="Europe/Lisbon")
    assert (len(result.of("transferred")), result.clips) == (5, 2)
    assert {one.source.name for one in result.outcomes if one.clip} == {
        "clip of it.MOV",
        "img_0002.mov",
    }
    assert count(root) == (2, 1, 2)
    assert sorted((clip[-3:], photo[:27]) for clip, photo in pairs(root).items()) == [
        ("MOV", "2023/7 - July/(2023-07-04) "),
        ("mov", "2023/7 - July/(2023-07-05) "),
    ]
    again = commands.take_in(root, source)
    assert not again.of("transferred") and count(root) == (2, 1, 2)


def test_what_would_come_says_so_too(tmp_path: Path, source: Path) -> None:
    result = commands.take_in(tmp_path / "library", source, dry_run=True)
    assert (len(result.of("transferred")), result.clips) == (5, 2)
    assert not (tmp_path / "library").exists()


def test_a_heic_keeps_the_mark_as_a_jpeg(tmp_path: Path) -> None:
    folder = tmp_path / "in"
    photo_file(folder / "marked.jpg", TAKEN, MARK)
    heic = folder / "IMG_0001.HEIC"
    shutil.copy2(Path(__file__).parent / "photos/flat.heic", heic)
    words = ["-tagsFromFile", str(folder / "marked.jpg"), "-makernotes", "-exif:all", str(heic)]
    subprocess.run(["exiftool", "-q", "-m", "-overwrite_original", *words], check=True)
    (folder / "marked.jpg").unlink()
    video_file(folder / "another name.MOV", CLIPPED, mark=MARK)
    commands.take_in(tmp_path / "library", folder)
    assert count(tmp_path / "library") == (1, 0, 1)


def test_the_photo_may_come_later_than_its_clip(tmp_path: Path, source: Path) -> None:
    root, first = tmp_path / "library", tmp_path / "first"
    first.mkdir()
    for name in ("clip of it.MOV", "img_0002.mov"):
        shutil.copy2(source / name, first)
    commands.take_in(root, first)
    assert count(root) == (0, 2, 0)
    commands.take_in(root, source)  # (its name is beside the photo here)
    assert count(root) == (2, 1, 2)


def test_two_photos_of_one_name_leave_a_doubt(tmp_path: Path) -> None:
    folder = tmp_path / "in"
    photo_file(folder / "IMG_1.JPG", TAKEN)
    photo_file(folder / "IMG_1.jpeg", TAKEN)
    video_file(folder / "IMG_1.MOV", "2023:07:04 18:30:05")
    commands.take_in(tmp_path / "library", folder)
    assert count(tmp_path / "library") == (2, 1, 0)


def test_the_same_name_in_another_folder_is_another_photo(tmp_path: Path) -> None:
    folder = tmp_path / "in"
    photo_file(folder / "100/IMG_1.JPG", TAKEN)
    video_file(folder / "101/IMG_1.MOV", "2023:07:04 18:30:05")
    commands.take_in(tmp_path / "library", folder)
    assert count(tmp_path / "library") == (1, 1, 0)


# --- in the library's own folders ---


def test_a_scan_ties_what_a_person_put_there(tmp_path: Path, source: Path) -> None:
    commands.scan(source, time_zone="Europe/Lisbon")
    assert pairs(source) == {"clip of it.MOV": "IMG_0001.JPG", "img_0002.mov": "IMG_0002.JPG"}
    assert count(source) == (2, 1, 2)


def test_without_its_photo_a_clip_is_a_video_again(tmp_path: Path, source: Path) -> None:
    commands.scan(source, time_zone="Europe/Lisbon")
    (source / "IMG_0002.JPG").rename(tmp_path / "away.jpg")
    commands.scan(source)
    assert count(source) == (1, 2, 1)
    (tmp_path / "away.jpg").rename(source / "IMG_0002.JPG")
    commands.scan(source)
    assert count(source) == (2, 1, 2)


def test_a_rebuild_knows_what_only_the_name_said(tmp_path: Path, source: Path) -> None:
    root = tmp_path / "library"
    commands.take_in(root, source, time_zone="Europe/Lisbon")
    before = pairs(root)
    kept = root / ".qfoto/data/clips.json"
    assert len(json.loads(kept.read_text("utf-8"))) == 1
    (root / ".qfoto/data/qfoto.db").unlink()
    commands.rebuild(root)
    assert pairs(root) == before and len(before) == 2
    assert len(json.loads(kept.read_text("utf-8"))) == 1


def test_an_undo_takes_a_clip_out_with_its_import(tmp_path: Path, source: Path) -> None:
    root, first, kept = tmp_path / "library", tmp_path / "first", tmp_path / "kept"
    first.mkdir()
    shutil.move(source / "IMG_0002.JPG", first)
    commands.take_in(root, first)
    commands.keep(root, kept)
    shutil.copy2(first / "IMG_0002.JPG", source)
    commands.take_in(root, source)
    commands.came_in(root, kept)
    assert count(root) == (2, 1, 2)
    commands.put_back(root, kept)
    assert count(root) == (1, 0, 0) and not (root / ".qfoto/data/clips.json").exists()


# --- a library from before ---


def make_older(root: Path) -> None:
    """The database as qfoto had it before it knew of clips."""
    path = root / ".qfoto/data/qfoto.db"
    with closing(sqlite3.connect(path)) as database:
        database.executescript(
            "DROP INDEX cx_photo_by_clip_of;"
            "ALTER TABLE cx_photo DROP COLUMN clip_of; ALTER TABLE cx_photo DROP COLUMN video_seconds;"
            "ALTER TABLE cx_photo DROP COLUMN live_photo_mark;"
            "ALTER TABLE cx_photo_status DROP COLUMN live_photo_read;"
            "UPDATE cx_library SET schema_version = 3; PRAGMA user_version = 3;"
        )
    (root / ".qfoto/data/clips.json").unlink(missing_ok=True)


def test_an_older_library_can_be_looked_at_and_stays_as_it_is(tmp_path: Path, source: Path) -> None:
    commands.take_in(tmp_path / "library", source, time_zone="Europe/Lisbon")
    root = tmp_path / "library"
    make_older(root)
    before = (root / ".qfoto/data/qfoto.db").read_bytes()
    assert count(root) == (2, 3, 0)
    assert commands.appearances(root) == []
    assert (root / ".qfoto/data/qfoto.db").read_bytes() == before


def test_an_older_library_learns_its_clips(
    tmp_path: Path, source: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "library"
    photo_file(source / "elsewhen.JPG", "2001:01:01 10:00:00")
    commands.take_in(root, source, time_zone="Europe/Lisbon")
    make_older(root)
    read: list[str] = []
    real = live._read

    def noting(library: Library, files: list[tuple[int, str]], *given: object) -> None:
        read.extend(path for _, path in files)
        real(library, files, *given)  # type: ignore[arg-type]

    monkeypatch.setattr(live, "_read", noting)
    commands.scan(root)
    assert count(root) == (3, 2, 1)  # (the second had only its name to show, and that is long gone)
    assert len(read) == 5 and not any("2001" in path for path in read)
    read.clear()
    commands.scan(root)
    assert read == []
    commands.take_in(root, source)  # the same folder again: there it has its name
    assert count(root) == (3, 1, 2)
