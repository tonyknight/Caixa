"""What a vault is for, and its settings."""

from __future__ import annotations

from pathlib import Path

import pytest

from qaudio import config, purposes
from qaudio.errors import QaudioError

HERE = Path("purpose.yaml")


def test_the_two_that_come_with_qaudio() -> None:
    music, spoken = purposes.known("music"), purposes.known("spoken")
    assert (music.centre, spoken.centre) == ("artist", "show")
    assert music.words["recording"] == ("song", "songs")
    assert spoken.words["centre"] == ("show", "shows")
    assert (music.play["go_on"], spoken.play["go_on"]) == (False, True)
    assert spoken.look_up == ("show",)
    with pytest.raises(QaudioError, match="There are: music, spoken"):
        purposes.known("birdsong")


def test_what_is_left_out_takes_the_usual() -> None:
    text = "\n".join(
        one
        for one in purposes.text("music").splitlines()
        if "even_volume" not in one and "look_up" not in one
    )
    changed = purposes.parse(text, HERE)
    assert changed.play["even_volume"] is True
    assert changed.look_up == ()


@pytest.mark.parametrize(
    ("find", "put", "says"),
    [
        ("centre: artist", "centre: colour", "`centre` should be artist or show, and is 'colour'"),
        ('"{artist}/{title}"', '"{singer}/{title}"', r"there is no \{singer\}"),
        ('"{artist}/{title}"', '"{artist}/[{title}"', r"a \[ has no \]"),
        ('"{artist}/{title}"', '"{artist}[/{title}]"', "in the same folder"),
        ('"{artist}/{title}"', '"../{title}"', "leads out of the vault"),
        ('"Unsorted/{file}"', '"{artist}/{file}"', "so that every file has one"),
        ("views: [artists,", "views: [tunes,", "`views` has 'tunes'"),
        ("recording: [song, songs]", "recording: song", r"\[song, songs\]"),
        ("title: Music", "title:", "`title` is missing"),
    ],
)
def test_a_mistake_is_named(find: str, put: str, says: str) -> None:
    text = purposes.text("music")
    assert find in text
    with pytest.raises(QaudioError, match=says):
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
    ],
)
def test_a_wrong_setting_is_named(tmp_path: Path, wrong: str) -> None:
    path = tmp_path / "vault.yaml"
    path.write_text(f"vault_id: x\n{wrong}\n", encoding="utf-8")
    with pytest.raises(QaudioError, match=f"`{wrong.split(':')[0]}` should be"):
        config.read(path)


def test_there_is_no_such_setting() -> None:
    with pytest.raises(QaudioError, match="no setting 'colour'"):
        config.new(colour="blue")
