"""What a vault is for, and its settings."""

from __future__ import annotations

from pathlib import Path

import pytest

from qvideo import config, purposes
from qvideo.errors import QvideoError

HERE = Path("purpose.yaml")


def test_the_two_that_come_with_qvideo() -> None:
    music, home = purposes.known("entertainment"), purposes.known("home")
    assert (music.centre, home.centre) == ("artist", "day")
    assert music.filing == ("{artist}/{file}", "Unsorted/{file}")
    assert home.filing == ("{year}/{file}", "Undated/{file}")
    assert (music.play["even_volume"], home.play["even_volume"]) == (True, False)
    assert (music.look_up, home.look_up) == (("artist",), ())  # nobody is asked about home videos
    with pytest.raises(QvideoError, match="There are: entertainment, home"):
        purposes.known("birdsong")


def test_what_is_left_out_takes_the_usual() -> None:
    text = "\n".join(
        one
        for one in purposes.text("entertainment").splitlines()
        if "even_volume" not in one and "look_up" not in one
    )
    changed = purposes.parse(text, HERE)
    assert changed.play["even_volume"] is False
    assert changed.look_up == ()


@pytest.mark.parametrize(
    ("find", "put", "says"),
    [
        ("centre: artist", "centre: colour", "`centre` should be artist or day, and is 'colour'"),
        ('"{artist}/{file}"', '"{singer}/{file}"', r"there is no \{singer\}"),
        ('"{artist}/{file}"', '"{artist}/[{file}"', r"a \[ has no \]"),
        ('"{artist}/{file}"', '"{artist}[/{file}]"', "in the same folder"),
        ('"{artist}/{file}"', '"../{file}"', "leads out of the vault"),
        ('"Unsorted/{file}"', '"{artist}/{file}"', "so that every file has one"),
        ("views: [artists,", "views: [tunes,", "`views` has 'tunes'"),
        ("video: [video, videos]", "video: video", r"\[video, videos\]"),
        ("title: Entertainment", "title:", "`title` is missing"),
    ],
)
def test_a_mistake_is_named(find: str, put: str, says: str) -> None:
    text = purposes.text("entertainment")
    assert find in text
    with pytest.raises(QvideoError, match=says):
        purposes.parse(text.replace(find, put), HERE)


def test_settings_are_written_with_what_they_mean_and_read_back(tmp_path: Path) -> None:
    path = tmp_path / "vault.yaml"
    made = config.new(in_place=True, look_up=False)
    config.write(path, made)
    text = path.read_text("utf-8")
    assert "\nlook_up: off\n" in text
    for key, meaning in config.EXPLAINED.items():
        assert f"# {meaning}\n{key}: " in text
    assert config.read(path) == made


def test_what_another_program_wrote_is_kept(tmp_path: Path) -> None:
    path = tmp_path / "vault.yaml"
    path.write_text("vault_id: 1-2\nlook_up: on\nshelf: [a, b]\n", encoding="utf-8")
    read = config.read(path)
    assert (read.look_up, read.other) == (True, {"shelf": ["a", "b"]})
    config.write(path, read)
    assert "shelf: [a, b]" in path.read_text("utf-8")


@pytest.mark.parametrize(
    "wrong",
    [
        "handling: keep",
        "in_place: maybe",
        "look_up: sometimes",
        "language: English",
        "loudness: loud",
        "loudness: 3",
        "time_zone: Porto",
    ],
)
def test_a_wrong_setting_is_named(tmp_path: Path, wrong: str) -> None:
    path = tmp_path / "vault.yaml"
    path.write_text(f"vault_id: x\n{wrong}\n", encoding="utf-8")
    with pytest.raises(QvideoError, match=f"`{wrong.split(':')[0]}` should be"):
        config.read(path)


def test_there_is_no_such_setting() -> None:
    with pytest.raises(QvideoError, match="no setting 'colour'"):
        config.new(colour="blue")
