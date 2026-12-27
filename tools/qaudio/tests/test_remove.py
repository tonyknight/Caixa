"""Deleting a vault that was brought in: all of it, and nothing that somebody put there (`remove_vault`)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from audio_family import Family, picture

from qaudio import commands
from qaudio.changes import Keeper
from qaudio.commands import QaudioError
from qaudio.vault import Vault

WHEN = "2026-12-01T10:00:00.000Z"


@pytest.fixture(scope="module")
def made(family: Family, tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("made") / "Songs"
    commands.take_in(root, family.music)
    return root


@pytest.fixture
def mine(made: Path, tmp_path: Path) -> Path:
    shutil.copytree(made, tmp_path / "Audio" / "Songs")
    return tmp_path / "Audio" / "Songs"


def seen(root: Path) -> list[str]:
    return [one.relative_to(root).as_posix() for one in root.rglob("*") if one.is_file() and one.relative_to(root).parts[0] != ".qaudio"]  # fmt: skip


def test_all_of_it_goes(mine: Path) -> None:
    many = seen(mine)
    done = commands.remove_vault(mine, many)
    assert done.files == len(many) and not done.left and not done.failed and not mine.exists()
    assert mine.parent.is_dir()
    with pytest.raises(QaudioError, match="no qaudio vault"):
        commands.remove_vault(mine, many)


def test_what_somebody_put_there_stays(mine: Path, family: Family) -> None:
    came, imports = seen(mine), [one.number for one in commands.imports(mine)]
    some = [one for one in came if one.endswith(".mp3")]
    # a person renames one, puts another there, has it scanned, and leaves a note in a folder
    moved = mine / Path(some[0]).with_name("renamed by hand.mp3")
    (mine / some[0]).rename(moved)
    shutil.copy2(next(family.radio.rglob("*.mp3")), mine / "my own.mp3")
    (mine / some[1]).with_name("letter.txt").write_text("Dear Ana", encoding="utf-8")
    commands.scan(mine)
    # qaudio writes a playlist and a text, and the person a word to it
    song = commands.recordings(mine)[0]
    code, _ = Keeper(mine).do(json.dumps({"playlists": [{"title": "Evening", "tracks": [song.fingerprint[:16]]}]}).encode())  # fmt: skip
    (mine / "Playlists").mkdir(exist_ok=True)
    (mine / "Playlists" / "Later.json").write_text(
        json.dumps({"playlist": {"title": "Later", "track": []}})
    )
    commands.scan(mine)
    done = commands.remove_vault(
        mine, [*came, "../outside.txt", "/etc/none", ".qaudio/vault.yaml"], imports
    )
    assert sorted(done.left) == sorted(
        ["my own.mp3", Path(some[1]).with_name("letter.txt").as_posix()]
    )
    assert not Vault.exists(mine) and not moved.exists() and (mine / "my own.mp3").is_file()


def test_a_picture_of_ones_own_stays(mine: Path) -> None:
    came = seen(mine)
    folder = (
        mine
        / Path(
            next(one.path for one in commands.recordings(mine) if one.path.count("/") > 1)
        ).parts[0]
    )
    (folder / "artist.jpg").write_bytes(picture((200, 30, 30)))
    commands.scan(mine)
    assert commands.remove_vault(mine, came).left == [f"{folder.name}/artist.jpg"]


def test_the_beginning_of_one_goes_too(made: Path, tmp_path: Path) -> None:
    root, asked = tmp_path / "Songs", iter([False] * 3 + [True] * 1000)
    assert commands.copy_vault(made, root, workers=1, cancelled=lambda: next(asked)).stopped
    assert not Vault.exists(root)
    commands.remove_vault(root, seen(root))
    assert not root.exists()


def test_not_while_something_works_on_it(mine: Path) -> None:
    many = seen(mine)
    with Vault.open(mine):
        with pytest.raises(commands.Busy):
            commands.remove_vault(mine, many)
    assert seen(mine) == many


def test_it_says_what_a_person_did(mine: Path) -> None:
    before = commands.by_person(mine)
    assert (
        set(before) == {"plays", "stars", "playlists", "names", "notes"}
        and commands.by_person(mine) == before
    )
    first = commands.recordings(mine)[0].fingerprint[:16]
    for what, said in (("stars", {first: [WHEN, 4]}), ("plays", [[first, WHEN]])):
        assert Keeper(mine).do(json.dumps({what: said}).encode())[0] == 200
        now = commands.by_person(mine)
        assert {one for one in now if now[one] != before[one]} == {what}
        before = now
    commands.scan(mine)
    assert commands.by_person(mine) == before
