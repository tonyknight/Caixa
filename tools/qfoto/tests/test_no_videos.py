"""A library that takes in no videos, but for the clips of Live Photos (`videos: false`)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from photo_family import photo_file, video_file

from qfoto import cli, commands
from qfoto.errors import QfotoError
from qfoto.intake import NO_VIDEOS
from qfoto.library import Library

pytestmark = pytest.mark.skipif(
    not (shutil.which("exiftool") and shutil.which("ffmpeg")),
    reason="exiftool or FFmpeg is missing",
)


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """Two Live Photos, one that says so and one by its name; a photo; and two videos."""
    folder = tmp_path / "in"
    photo_file(folder / "IMG_0001.JPG", "2023:07:04 18:30:05", "MARK", "+01:00")
    video_file(folder / "of it.MOV", "2023:07:04 18:30:04+01:00", mark="MARK")
    photo_file(folder / "IMG_0002.JPG", "2023:07:05 10:00:00")
    video_file(folder / "IMG_0002.MOV", "2023:07:05 10:00:02")
    photo_file(folder / "IMG_0003.JPG", "2023:07:05 11:00:00")
    video_file(folder / "IMG_0003.MOV", "2023:07:05 12:00:00", seconds=2)
    video_file(folder / "VID_0004.MOV", "2023:07:06 11:00:00+01:00", seconds=5)
    return folder


def count(root: Path) -> tuple[int, int, int]:
    about = commands.about(root)
    return about.photos, about.videos, about.clips


def names(folder: Path) -> list[str]:
    return sorted(one.name for one in folder.iterdir())


def test_videos_stay_and_the_summary_says_so(tmp_path: Path, source: Path) -> None:
    root, before = tmp_path / "library", names(source)
    would = commands.take_in(root, source, videos=False, dry_run=True)
    result = commands.take_in(root, source, videos=False)
    for one in (would, result):
        assert (len(one.of("transferred")), one.clips, one.videos_left) == (5, 2, 2)
        left = {out.source.name for out in one.outcomes if out.reason == NO_VIDEOS}
        assert left == {"IMG_0003.MOV", "VID_0004.MOV"}
        assert "2 videos left where they are: this library takes none in" in cli.said(one)
        assert "skipped" not in cli.said(one)
    assert count(root) == (3, 0, 2) and names(source) == before
    assert not list((root / ".qfoto").glob("incoming/*"))
    settings = (root / ".qfoto/library.yaml").read_text("utf-8")
    assert "\nvideos: false\n" in settings  # a new library is set so


def test_in_a_move_they_stay_as_well(tmp_path: Path, source: Path) -> None:
    commands.take_in(tmp_path / "library", source, videos=False, move=True)
    assert names(source) == ["IMG_0003.MOV", "VID_0004.MOV"]


def test_a_sidecar_that_a_photo_shares_stays_with_the_video(tmp_path: Path, source: Path) -> None:
    for name in ("IMG_0002", "IMG_0003"):  # (the first is a clip, and goes with its photo)
        (source / f"{name}.xmp").write_text("<x:xmpmeta xmlns:x='adobe:ns:meta/'/>")
    commands.take_in(tmp_path / "library", source, videos=False, move=True)
    assert names(source) == ["IMG_0003.MOV", "IMG_0003.xmp", "VID_0004.MOV"]
    assert len(list((tmp_path / "library").rglob("(*.xmp"))) == 3


def test_one_that_is_there_from_before_is_there(tmp_path: Path, source: Path) -> None:
    root = tmp_path / "library"
    commands.take_in(root, source / "VID_0004.MOV")
    for dry in (True, False):
        result = commands.take_in(root, source, videos=False, dry_run=dry)
        assert result.videos_left == 1 and result.reasons["duplicate"] == 1
    commands.take_in(root, source, videos=False, move=True)
    assert names(source) == ["IMG_0003.MOV"]


def test_whoever_changes_nothing_has_them_all(tmp_path: Path, source: Path) -> None:
    root = tmp_path / "library"
    result = commands.take_in(root, source)
    assert result.videos_left == 0 and "left where they are" not in cli.said(result)
    assert count(root) == (3, 2, 2)
    settings = root / ".qfoto/library.yaml"
    older = settings.read_text("utf-8").replace(
        "\nvideos: true\n", "\n"
    )  # from before it was there
    settings.write_text(older, "utf-8")
    video_file(source / "VID_0005.MOV", "2023:07:07 11:00:00+01:00")
    assert len(commands.take_in(root, source).of("transferred")) == 1


def test_it_can_be_said_for_one_import(tmp_path: Path, source: Path) -> None:
    root, more = tmp_path / "library", tmp_path / "more"
    commands.take_in(root, source)
    video_file(more / "VID_0005.MOV", "2023:07:07 11:00:00+01:00")
    assert commands.take_in(root, more, videos=False).videos_left == 1
    assert commands.take_in(root, more).videos_left == 0
    assert count(root) == (3, 3, 2)


def test_the_owner_changes_it(tmp_path: Path, source: Path) -> None:
    root, more = tmp_path / "library", tmp_path / "more"
    commands.take_in(root, source)
    commands.take_videos(root, False)
    video_file(more / "VID_0005.MOV", "2023:07:07 11:00:00+01:00")
    assert commands.take_in(root, more).videos_left == 1
    assert count(root) == (3, 2, 2)  # those that were in it stay
    settings = root / ".qfoto/library.yaml"
    settings.write_text(
        settings.read_text("utf-8").replace("\nvideos: false\n", "\nvideos: some\n")
    )
    with pytest.raises(QfotoError, match="`videos` should be true or false"):
        commands.take_in(root, more)


# --- in the library's own folders ---


def test_a_scan_takes_up_only_clips(source: Path) -> None:
    report = commands.scan(source, time_zone="Europe/Lisbon", videos=False)
    assert report.left == [("IMG_0003.MOV", NO_VIDEOS), ("VID_0004.MOV", NO_VIDEOS)]
    assert count(source) == (3, 0, 2)
    assert "2 files left out: a video, and this library takes none in" in cli.scanned(report)
    assert commands.scan(source).added == []
    (source / "IMG_0003.JPG").rename(source / "another.JPG")
    video_file(source / "another.MOV", "2023:07:05 11:00:01")  # one beside a photo that was there
    assert commands.scan(source).added == ["another.MOV"]
    assert count(source) == (3, 0, 3)


def test_a_scan_keeps_those_there_were_also_when_they_are_moved(source: Path) -> None:
    commands.scan(source, time_zone="Europe/Lisbon")
    commands.take_videos(source, False)
    (source / "trip").mkdir()
    (source / "VID_0004.MOV").rename(source / "trip/The lake.MOV")
    report = commands.scan(source)
    assert report.moved == [("VID_0004.MOV", "trip/The lake.MOV")] and not report.left
    assert count(source) == (3, 2, 2)


def test_a_rebuild_too_and_it_knows_the_clips(tmp_path: Path, source: Path) -> None:
    root = tmp_path / "library"
    commands.take_in(root, source, videos=False, time_zone="Europe/Lisbon")
    with Library.open(root, read_only=True) as library:
        ask = "SELECT file_path, clip_of IS NOT NULL FROM cx_photo ORDER BY file_path"
        before = library.database.execute(ask).fetchall()
    video_file(root / "put here.MOV", "2023:07:08 11:00:00+01:00")
    (root / ".qfoto/data/qfoto.db").unlink()
    assert commands.rebuild(root).left == [("put here.MOV", NO_VIDEOS)]
    with Library.open(root, read_only=True) as library:
        assert library.database.execute(ask).fetchall() == before
