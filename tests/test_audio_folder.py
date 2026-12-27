"""A plain folder of audio becomes a vault, or adds to one that the box has (Phase1-QaudioIntegration, D11, R6)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
from qaudio import commands, ffmpeg

from caixa import audio
from caixa.audio import names
from caixa.box import Box
from caixa.collectors.audio import Audio
from caixa.collectors.base import Cancelled, Progress
from caixa.collectors.inputs import InputError


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Our Family")


def quiet(step: Progress) -> None:
    pass


def seen(folder: Path) -> dict[str, bytes]:
    return {str(f.relative_to(folder)): f.read_bytes() for f in folder.rglob("*") if f.is_file()}


def test_it_asks_whether_it_is_music_or_spoken_word(box: Box, audio_family: Any) -> None:
    asked = Audio().ask(audio_family.music, box)
    into = asked.options_schema["properties"]["into"]
    assert asked.about == [f"{audio_family.music.name}: a folder that is not a qaudio vault yet."]
    assert into["enum"] == ["new:music", "new:spoken"] and "default" not in into
    assert into["x-labels"]["new:spoken"] == "A new vault of spoken word"
    assert asked.options_schema["required"] == ["into", "name"]
    name = asked.options_schema["properties"]["name"]
    assert name["default"] == audio_family.music.name and name["x-when"] == {
        "option": "into",
        "is": ["new:music", "new:spoken"],
    }
    for options in ({}, {"into": "music"}, {"into": "in:Nothing"}):
        with pytest.raises(
            InputError, match="music, or spoken word|no vault that is called Nothing"
        ):
            Audio().preview(audio_family.music, options, box)


def test_a_folder_becomes_a_vault(box: Box, audio_family: Any) -> None:
    before = seen(audio_family.music)
    options = {"into": "new:music", "name": "Songs"}
    said = Audio().preview(audio_family.music, options, box)
    assert seen(audio_family.music) == before and not audio.root(box).exists()
    assert (
        said.about[0] == "Songs: a new vault of music."
        and "artists" in said.about[1]
        and "songs" in said.about[1]
    )
    assert said.about[-1].startswith("They take ") and said.first <= said.last and not said.blocked
    told: list[Progress] = []
    result = Audio().run(box, audio_family.music, options, told.append)
    songs = audio.root(box) / "Songs"
    about = commands.about(songs)
    assert seen(audio_family.music) == before and about.purpose == "music"
    assert (
        result.inserted == said.items == about.recordings
        and result.unchanged
        and not result.originals_removed
    )
    assert any("converted" in line for line in result.warnings) and any(
        "Unsorted" in line for line in result.warnings
    )
    # how loud each is was heard in the same job, and the pages are there
    assert told[-1].stage == "rendering" and "measuring" in {step.stage for step in told}
    assert commands.page(audio.root(box)) and not commands.measure(songs).measured
    # the same folder once more brings nothing twice, and is offered the vault it made
    asked = Audio().ask(audio_family.music, box)
    assert asked.options_schema["properties"]["into"]["default"] == "in:Songs"
    for again in (options, {"into": "in:Songs"}):
        said = Audio().preview(audio_family.music, again, box)
        assert said.items == 0 and not said.blocked and "there already" in said.warnings[0]
        assert Audio().run(box, audio_family.music, again, quiet).inserted == 0
    assert commands.about(songs).recordings == about.recordings


def test_spoken_word_speaks_of_shows(box: Box, audio_family: Any) -> None:
    said = Audio().preview(audio_family.radio, {"into": "new:spoken"}, box)
    assert "a new vault of spoken word" in said.about[0]
    assert (
        "shows" in said.about[1]
        and "episodes" in said.about[1]
        and "songs" not in " ".join(said.about)
    )
    Audio().run(box, audio_family.radio, {"into": "new:spoken"}, quiet)
    [radio] = audio.vaults(box)
    assert radio.name == audio_family.radio.name and commands.about(radio).purpose == "spoken"


def test_a_folder_adds_to_a_vault_of_the_box(
    box: Box, audio_vaults: Path, audio_family: Any, tmp_path: Path
) -> None:
    Audio().run(box, audio_vaults / "Songs", {"name": "Music"}, quiet)
    before = commands.about(audio.root(box) / "Music").recordings
    more = tmp_path / "more"
    shutil.copytree(audio_family.music, more)
    old = max(more.rglob("*.mp3"), key=lambda one: one.stat().st_size)
    data = bytearray(old.read_bytes())
    data[-60:-20] = b"x" * 40
    old.with_name("new one.mp3").write_bytes(bytes(data))
    into = Audio().ask(more, box).options_schema["properties"]["into"]
    assert into["x-labels"]["in:Music"] == "Music, the vault of music that the box has"
    said = Audio().preview(more, {"into": "in:Music"}, box)
    assert said.items == 1 and said.about[0] == "Into Music, the vault of music that the box has."
    assert Audio().run(box, more, {"into": "in:Music"}, quiet).inserted == 1
    assert commands.about(audio.root(box) / "Music").recordings == before + 1
    # a new vault cannot have that name; nor can one that comes from a folder kept by another program take files
    said = Audio().preview(audio_family.radio, {"into": "new:spoken", "name": "music"}, box)
    assert "another vault called music already" in said.blocked and said.items
    with pytest.raises(InputError, match="another vault called music"):
        Audio().run(box, audio_family.radio, {"into": "new:spoken", "name": "music"}, quiet)
    kept = tmp_path / "Kept"
    shutil.copytree(audio_family.music, kept)
    commands.use_in_place(kept)
    Audio().run(box, kept, {}, quiet)
    into = Audio().ask(audio_family.radio, box).options_schema["properties"]["into"]
    assert "another program keeps" in into["x-unavailable"]["in:Kept"]
    with pytest.raises(InputError, match="another program keeps"):
        Audio().preview(audio_family.radio, {"into": "in:Kept"}, box)


def test_moved_the_originals_go_once_their_copies_are_checked(
    box: Box, audio_family: Any, tmp_path: Path
) -> None:
    source = tmp_path / "Mine"
    shutil.copytree(audio_family.radio, source)
    options = {"into": "new:spoken", "move": True}
    said = Audio().preview(source, options, box)
    assert "cannot be undone" in " ".join(said.warnings)
    result = Audio().run(box, source, options, quiet)
    assert result.originals_removed == result.inserted > 0
    assert not [one for one in source.rglob("*.mp3") if one.is_file()] or result.unchanged


def test_without_ffmpeg_what_cannot_be_played_stays(
    box: Box, audio_family: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ffmpeg, "tool", lambda name="ffmpeg": None)
    options = {"into": "new:music", "name": "Songs"}
    said = Audio().preview(audio_family.music, options, box)
    assert any("needs FFmpeg" in line for line in said.warnings) and said.items
    result = Audio().run(box, audio_family.music, options, quiet)
    assert result.inserted == said.items and any(
        "FFmpeg is not installed" in line for line in result.warnings
    )


def test_a_folder_without_audio_leaves_no_vault(box: Box, tmp_path: Path) -> None:
    (tmp_path / "letters").mkdir()
    (tmp_path / "letters" / "one.txt").write_text("Dear Ana", encoding="utf-8")
    assert Audio().preview(tmp_path / "letters", {"into": "new:music"}, box).items == 0
    with pytest.raises(InputError, match="no audio"):
        Audio().run(box, tmp_path / "letters", {"into": "new:music"}, quiet)
    assert not audio.root(box).exists()


def test_without_room_it_says_first_what_it_found(
    box: Box, audio_family: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    little = shutil.disk_usage(box.root)._replace(free=5000)
    monkeypatch.setattr(shutil, "disk_usage", lambda _: little)
    said = Audio().preview(audio_family.radio, {"into": "new:spoken"}, box)
    assert (
        said.items
        and "a new vault of spoken word" in said.about[0]
        and "not enough room" in said.blocked
    )


def test_stopped_it_goes_on_with_the_vault_it_made(box: Box, audio_family: Any) -> None:
    def stop(step: Progress) -> None:
        if step.stage in ("importing", "converting") and step.current >= 3:
            raise Cancelled()

    options = {"into": "new:music", "name": "Songs", "workers": 1}
    with pytest.raises(Cancelled):
        Audio().run(box, audio_family.music, options, stop)
    [songs] = audio.vaults(box)
    half = commands.about(songs).recordings
    assert 0 < half and names.called(box, "Songs") == songs
    Audio().run(box, audio_family.music, options, quiet)
    whole = commands.about(songs).recordings
    assert audio.vaults(box) == [songs] and whole > half
    fresh = Audio().preview(audio_family.music, {"into": "new:music", "name": "Another"}, box)
    assert fresh.items == whole
