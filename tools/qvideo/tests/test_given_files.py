"""What another program hands over: files that it names, and a playlist of them."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import video_family
from test_importer import contents

from qvideo import commands
from qvideo.errors import QvideoError


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """Photos and videos side by side, some with a sidecar, as a photo program keeps them."""
    folder = tmp_path / "Photos"
    (folder / "2011").mkdir(parents=True)
    for look, name in enumerate(("2011/(2011-07-04) 18-30-05 [001].mov", "2011/(2011-07-04) 18-40-00 [002].mov", "clip.mov")):  # fmt: skip
        video_family.film(folder / name, "avc", look + 1, 1)
        (folder / name).with_suffix(".jpg").write_bytes(b"a photo of its own")
    (folder / "2011/(2011-07-04) 18-30-05 [001].mov.xmp").write_text("<x:xmpmeta xmlns:x='adobe:ns:meta/'/>")  # fmt: skip
    (folder / "2011/(2011-07-04) 18-30-05 [001].srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nHello\n")  # fmt: skip
    return folder


def test_only_the_files_that_are_named(tmp_path: Path, folder: Path) -> None:
    before = contents(folder)
    named = [folder / "2011/(2011-07-04) 18-30-05 [001].mov", "clip.mov", folder / "gone.mov"]
    said = commands.take_in(
        tmp_path / "v", folder, purpose="home", only=named, move=True, dry_run=True
    )
    assert {one.source.name for one in said.of("transferred")} == {"(2011-07-04) 18-30-05 [001].mov", "clip.mov"}  # fmt: skip
    assert contents(folder) == before and not (tmp_path / "v").exists()

    done = commands.take_in(tmp_path / "v", folder, purpose="home", only=named, move=True)
    assert len(done.outcomes) == 2 and not done.others
    # A sidecar and subtitles go with their video. The photo of the same name is not its cover.
    assert set(contents(folder)) == {
        "2011/(2011-07-04) 18-30-05 [001].jpg",
        "2011/(2011-07-04) 18-40-00 [002].jpg",
        "2011/(2011-07-04) 18-40-00 [002].mov",
        "clip.jpg",
    }
    here = set(contents(tmp_path / "v"))
    assert {f"2011/(2011-07-04) 18-30-05 [001].{one}" for one in ("mov", "mov.xmp", "srt")} <= here
    assert not any(one.endswith(".jpg") for one in here)

    # The same call once more, or one that names nothing, has nothing to do.
    assert not commands.take_in(tmp_path / "v", folder, only=named, move=True).outcomes
    assert not commands.take_in(tmp_path / "v", folder, only=[], move=True).outcomes
    with pytest.raises(QvideoError, match="is not in"):
        commands.take_in(tmp_path / "v", folder, only=[tmp_path / "elsewhere.mov"])


def test_a_file_is_known_by_its_own_fingerprint(tmp_path: Path, folder: Path) -> None:
    files = {hashlib.sha256(one.read_bytes()).hexdigest() for one in folder.rglob("*.mov")}
    commands.take_in(tmp_path / "v", folder, purpose="home")
    assert {one.file for one in commands.videos(tmp_path / "v")} == files


def test_a_playlist_from_another_program(tmp_path: Path, folder: Path) -> None:
    root = tmp_path / "v"
    commands.take_in(root, folder, purpose="home")
    first, second, *_ = [one.fingerprint for one in commands.videos(root)]
    file = commands.add_playlist(root, "At the lake", [second, first], note="All of July")
    assert file == "Playlists/At the lake.json" and commands.about(root).playlists == 1
    [said] = [json.loads((root / file).read_text("utf-8"))["playlist"]]
    assert (said["title"], said["annotation"]) == ("At the lake", "All of July")
    assert [second in str(one["identifier"]) for one in said["track"]] == [True, False]

    # Told twice, it is there once; another of its name gets a file of its own.
    assert commands.add_playlist(root, "At the lake", [second, first], note="All of July") == file
    assert commands.about(root).playlists == 1
    assert commands.add_playlist(root, "At the lake", [first]) == "Playlists/At the lake 2.json"
    with pytest.raises(QvideoError, match="not in this vault"):
        commands.add_playlist(root, "Lost", ["0" * 64])
    with pytest.raises(QvideoError, match="needs a name"):
        commands.add_playlist(root, "  ", [first])
    assert commands.about(root).playlists == 2
