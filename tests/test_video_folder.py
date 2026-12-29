"""A plain folder of videos becomes a vault, or adds to one that the box has (Istanbul/QVideo, D32, R17)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
from qvideo import commands, ffmpeg

from caixa import video
from caixa.box import Box
from caixa.collectors.base import Cancelled, Progress
from caixa.collectors.inputs import InputError
from caixa.collectors.video import Video


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Our Family")


def quiet(step: Progress) -> None:
    pass


def seen(folder: Path) -> dict[str, bytes]:
    return {str(f.relative_to(folder)): f.read_bytes() for f in folder.rglob("*") if f.is_file()}


def test_two_questions_and_a_name_that_follows_the_first(box: Box, video_family: Any) -> None:
    asked = Video().ask(video_family.home, box)
    into, name = (asked.options_schema["properties"][one] for one in ("into", "name"))
    assert asked.about == ["home videos: a folder that is not a qvideo vault yet."]
    assert into["enum"] == ["new:entertainment", "new:home"] and "default" not in into
    assert into["x-labels"]["new:home"] == "A new vault of home videos"
    assert "such as music videos" in into["x-labels"]["new:entertainment"]
    assert asked.options_schema["required"] == ["into", "name"]
    assert "default" not in name and name["x-suggested"] == {
        "option": "into",
        "names": {"new:entertainment": "Music Videos", "new:home": "Home Videos"},
    }
    with pytest.raises(InputError, match="home videos, or entertainment"):
        Video().preview(video_family.home, {}, box)


def test_home_videos_are_filed_by_year_under_their_own_names(box: Box, video_family: Any) -> None:
    before = seen(video_family.home)
    options = {"into": "new:home"}
    said = Video().preview(video_family.home, options, box)
    assert seen(video_family.home) == before and not video.root(box).exists()
    assert said.about[:3] == [
        "Home Videos: a new vault of home videos.",
        "New: 19 videos.",
        "From 1994 to 2023.",
    ]
    assert "Ana Cruz" in said.about[3] and "Lake House" in said.about[3]
    assert said.about[4].startswith("They take ") and (said.first, said.last) == ("1994", "2023")
    warned = "\n".join(said.warnings)
    assert "3 have no date: in the folder Undated, until they have one." in warned
    assert "1 gets a number behind the name" in warned
    assert "stays where it is: the clip of a Live Photo, which stays with its photo" in warned
    told: list[Progress] = []
    result = Video().run(box, video_family.home, options, told.append)
    [home] = video.vaults(box)
    assert home.name == "Home Videos" and seen(video_family.home) == before
    assert result.inserted == 19 == commands.about(home).videos and not result.originals_removed
    names = {one.name for one in video_family.home.rglob("*") if one.is_file()}
    renamed = {one.path for one in commands.videos(home) if Path(one.path).name not in names}
    assert renamed == {
        "Undated/clip 2.mp4"
    }  # (two have the same name: nothing else has another one)
    # its pictures were made in the same job, and the pages are there
    assert told[-1].stage == "rendering" and {"copying", "stills"} <= {step.stage for step in told}
    assert all(one.still for one in commands.videos(home)) and commands.page(video.root(box))
    # the same folder once more brings nothing twice, and is offered the vault it made
    asked = Video().ask(video_family.home, box)
    assert asked.options_schema["properties"]["into"]["default"] == "in:Home Videos"
    for again in (options, {"into": "in:Home Videos"}):
        said = Video().preview(video_family.home, again, box)
        assert said.items == 0 and not said.blocked and "there already" in said.warnings[0]
        assert Video().run(box, video_family.home, again, quiet).inserted == 0
    assert commands.about(home).videos == 19 and video.vaults(box) == [home]


def test_music_videos_are_filed_by_artist(box: Box, video_family: Any) -> None:
    options = {"into": "new:entertainment"}
    said = Video().preview(video_family.music, options, box)
    assert said.about[0] == "Music Videos: a new vault of entertainment."
    assert said.about[1] == "New: 5 artists and 14 videos." and "tags" not in " ".join(said.about)
    warned = "\n".join(said.warnings)
    assert "1 does not say whose it is: in the folder Unsorted, until its name does." in warned
    assert "of a kind that browsers do not play" in warned and "copy-protected" in warned
    assert "could not be read" in warned  # (one is broken)
    Video().run(box, video_family.music, options, quiet)
    music = video.root(box) / "Music Videos"
    assert (
        music / "The Paper Lanterns" / "[The Paper Lanterns] [Night Ferry] [1981].mp4"
    ).is_file()
    assert commands.about(music).purpose == "entertainment"


def test_a_folder_adds_to_a_vault_of_the_box(
    box: Box, video_vaults: Path, video_family: Any, tmp_path: Path
) -> None:
    from video_family import film

    Video().run(box, video_vaults / "Home Videos", {}, quiet)
    more = tmp_path / "Tapes"
    more.mkdir()
    film(more / "(1991-05-01) [Marta Costa].mp4", "avc", 91, 1)
    asked = Video().ask(more, box).options_schema["properties"]
    assert (
        asked["into"]["x-labels"]["in:Home Videos"]
        == "Home Videos, the vault of home videos that the box has"
    )
    assert asked["name"]["x-suggested"]["names"]["new:home"] == "Tapes"  # (the first name is taken)
    said = Video().preview(more, {"into": "in:Home Videos"}, box)
    assert (
        said.items == 1
        and said.about[0] == "Into Home Videos, the vault of home videos that the box has."
    )
    assert Video().run(box, more, {"into": "in:Home Videos"}, quiet).inserted == 1
    assert (video.root(box) / "Home Videos" / "1991" / "(1991-05-01) [Marta Costa].mp4").is_file()
    said = Video().preview(
        video_family.music, {"into": "new:entertainment", "name": "home videos"}, box
    )
    assert "another vault called home videos already" in said.blocked


def test_moved_the_originals_go_once_their_copies_are_checked(
    box: Box, video_family: Any, tmp_path: Path
) -> None:
    source = tmp_path / "Mine"
    shutil.copytree(video_family.home, source)
    options = {"into": "new:home", "move": True}
    assert "cannot be undone" in " ".join(Video().preview(source, options, box).warnings)
    result = Video().run(box, source, options, quiet)
    assert result.originals_removed == result.inserted > 0


def test_without_ffmpeg_it_says_so_at_once(
    box: Box, video_family: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ffmpeg, "tool", lambda name="ffmpeg": None)
    with pytest.raises(InputError, match="FFmpeg"):
        Video().preview(video_family.home, {"into": "new:home"}, box)
    assert not video.root(box).exists()


def test_a_folder_without_videos_leaves_no_vault(box: Box, tmp_path: Path) -> None:
    (tmp_path / "letters").mkdir()
    (tmp_path / "letters" / "one.txt").write_text("Dear Ana", encoding="utf-8")
    assert Video().preview(tmp_path / "letters", {"into": "new:home"}, box).items == 0
    with pytest.raises(InputError, match="no videos"):
        Video().run(box, tmp_path / "letters", {"into": "new:home"}, quiet)
    assert not video.root(box).exists()


def test_stopped_it_goes_on_with_the_vault_it_made(box: Box, video_family: Any) -> None:
    def stop(step: Progress) -> None:
        if step.stage == "copying" and step.current > 0:
            raise Cancelled()

    options = {"into": "new:home", "workers": 1}
    with pytest.raises(Cancelled):
        Video().run(box, video_family.home, options, stop)
    [home] = video.vaults(box)
    assert 0 < commands.about(home).videos < 19
    Video().run(box, video_family.home, options, quiet)
    assert video.vaults(box) == [home] and commands.about(home).videos == 19
