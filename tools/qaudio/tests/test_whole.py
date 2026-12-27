"""A whole vault in another folder: complete, checked, and nothing read again (`copy_vault`)."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

import pytest
from audio_family import Family

from qaudio import commands, reading, whole
from qaudio.changes import Keeper
from qaudio.commands import QaudioError
from qaudio.vault import Vault


@pytest.fixture(scope="module")
def made(family: Family, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A vault with music in it that somebody has used. Read-only."""
    root = tmp_path_factory.mktemp("made") / "My songs"
    commands.take_in(root, family.music)
    first = commands.recordings(root)[0].fingerprint[:16]
    when = "2026-12-01T10:00:00.000Z"
    code, _ = Keeper(root).do(
        json.dumps({"stars": {first: [when, 5]}, "plays": [[first, when]]}).encode()
    )
    assert code == 200 and commands.recordings(root)[0].stars == 5
    (root / "Playlists").mkdir(exist_ok=True)
    (root / "Playlists" / "Evening.json").write_text(
        json.dumps({"playlist": {"title": "Evening", "track": [{"identifier": f"qaudio:{first}"}]}})
    )
    commands.scan(root)
    return root


@pytest.fixture
def mine(made: Path, tmp_path: Path) -> Path:
    shutil.copytree(made, tmp_path / "from" / "My songs")
    return tmp_path / "from" / "My songs"


def audio(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and ".qaudio" not in path.parts and path.name != "index.html"
    }


def held(root: Path) -> Any:
    said = commands.about(root)
    return (
        said.id,
        said.recordings,
        said.names,
        said.albums,
        said.playlists,
        said.years,
        said.missing,
    )


def test_it_comes_whole_and_nothing_is_read(
    made: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before, told = audio(made), []

    def never(_workers: object, items: list[object], *_: object) -> Any:
        assert not items, "something was read again"
        return iter(())

    monkeypatch.setattr(reading, "fingerprints", never)
    to = tmp_path / "Box" / "Audio" / "Music"
    said = commands.copy_vault(made, to, dry_run=True)
    assert (
        said.files > len(before)
        and 0 < said.needed == said.bytes < said.free
        and not to.parent.exists()
    )
    said = commands.copy_vault(made, to, progress=lambda *how: told.append(how))
    assert not said.failed and not said.stopped and not said.renamed
    assert audio(to) == before == audio(made) and held(to) == held(made)
    assert {what for what, *_ in told} >= {"copying"} and all(
        0 < done <= total for _, total, done, _ in told
    )
    assert commands.recordings(to) == commands.recordings(made)
    assert "<title>Music</title>" in (to / "index.html").read_text(
        "utf-8"
    )  # called as its folder is
    assert commands.about(to).title == "Music" and commands.about(to).kind == "Music"
    assert not commands.scan(to)
    with pytest.raises(QaudioError, match="already a qaudio vault"):
        commands.copy_vault(made, to)


def test_a_move_on_one_disk_renames_the_folder(mine: Path, tmp_path: Path) -> None:
    before, was = audio(mine), held(mine)
    to = tmp_path / "Audio" / "Music"
    assert commands.copy_vault(mine, to, move=True, dry_run=True).needed == 0
    assert commands.copy_vault(mine, to, move=True).renamed
    assert audio(to) == before and held(to) == was and not mine.exists()


def test_a_move_to_another_disk_deletes_what_was_checked(
    mine: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(whole, "_same_disk", lambda *_: False)
    before, was = audio(mine), held(mine)
    (mine / ".hidden").write_text("not qaudio's")
    said = commands.copy_vault(mine, tmp_path / "Audio" / "Music", move=True)
    assert said.originals_removed >= len(before) and audio(tmp_path / "Audio" / "Music") == before
    assert held(tmp_path / "Audio" / "Music") == was
    assert [one.name for one in mine.iterdir()] == [".hidden"]


def test_stopped_it_is_no_vault_and_goes_on(made: Path, tmp_path: Path) -> None:
    to, asked = tmp_path / "Music", []

    def after_some() -> bool:
        asked.append(1)
        return len(asked) > 4

    said = commands.copy_vault(made, to, workers=1, cancelled=after_some)
    assert said.stopped and not Vault.exists(to) and 0 < len(audio(to))
    came = {name: (to / name).stat().st_ino for name in audio(to)}
    left = commands.copy_vault(made, to, dry_run=True)
    assert 0 < left.needed < left.bytes
    commands.copy_vault(made, to)
    assert audio(to) == audio(made) and held(to) == held(made)
    assert {
        name: (to / name).stat().st_ino for name in came
    } == came  # (those were not copied twice)


def test_stopped_at_the_very_end_it_goes_on_too(
    mine: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(whole, "_same_disk", lambda *_: False)
    to, before = tmp_path / "Music", audio(mine)
    real = whole.scan.scan

    def cut_off(*_: object, **__: object) -> Any:
        raise KeyboardInterrupt

    monkeypatch.setattr(whole.scan, "scan", cut_off)
    with pytest.raises(KeyboardInterrupt):
        commands.copy_vault(mine, to, move=True)
    assert audio(mine) == before  # nothing is deleted before all of it is there
    monkeypatch.setattr(whole.scan, "scan", real)
    assert commands.copy_vault(mine, to, move=True).originals_removed
    assert audio(to) == before and not mine.exists()


def test_a_file_that_does_not_come_is_said_and_stays(
    mine: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(whole, "_same_disk", lambda *_: False)
    broken = commands.recordings(mine)[0].path
    real = shutil.copystat

    def copystat(one: Any, other: Any, **how: Any) -> None:
        if Path(one) == mine / broken:
            raise OSError(5, "Input/output error")
        real(one, other, **how)

    monkeypatch.setattr(whole.shutil, "copystat", copystat)
    said = commands.copy_vault(mine, tmp_path / "Music", move=True)
    assert said.failed == [(broken, "Input/output error")]
    assert (mine / broken).is_file() and commands.about(tmp_path / "Music").missing == 1


def test_what_cannot_be(
    made: Path, mine: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    full = tmp_path / "full"
    full.mkdir()
    (full / "letter.txt").write_text("x")
    for to, why in (
        (full, "something in it"),
        (made / "Copy", "one inside the other"),
        (made, "one inside the other"),
    ):
        with pytest.raises(QaudioError, match=why):
            commands.copy_vault(made, to)
    with pytest.raises(QaudioError, match="cannot have another in it"):
        commands.copy_vault(made, mine / "Copy")
    with pytest.raises(QaudioError, match="no qaudio vault"):
        commands.copy_vault(full, tmp_path / "Music")
    with Vault.open(mine), pytest.raises(commands.Busy):
        commands.copy_vault(mine, tmp_path / "Music")
    few = shutil.disk_usage(tmp_path)._replace(free=1000)
    monkeypatch.setattr(whole.shutil, "disk_usage", lambda _: few)
    assert commands.copy_vault(made, tmp_path / "Music", dry_run=True).free == 1000
    with pytest.raises(QaudioError, match="not enough room"):
        commands.copy_vault(made, tmp_path / "Music")
    assert not (tmp_path / "Music").exists()


def test_of_a_folder_another_program_keeps_only_the_vault_comes(
    own_family: Family, tmp_path: Path
) -> None:
    root = own_family.music
    (root / "iTunes Library.itl").write_text("its own")
    (root / "Album Artwork" / "Cache").mkdir(parents=True)
    (root / "Album Artwork" / "Cache" / "1.itc").write_text("its own")
    commands.use_in_place(root)
    before = audio(root)
    with pytest.raises(QaudioError, match="copied, not moved"):
        commands.copy_vault(root, tmp_path / "Music", move=True)
    commands.copy_vault(root, tmp_path / "Music")
    came = audio(tmp_path / "Music")
    assert not [one for one in came if "itl" in one or "Artwork" in one]
    assert set(came) >= {one.path for one in commands.recordings(root)}
    assert commands.about(tmp_path / "Music").in_place and held(tmp_path / "Music") == held(root)
    assert audio(root) == before


def test_the_page_above_follows_and_is_there_for_one_too(mine: Path, tmp_path: Path) -> None:
    around = tmp_path / "Audio"
    commands.copy_vault(mine, around / "Music")
    assert commands.page(around) is None  # qaudio itself makes none for one
    assert commands.page_above(around) == around / "index.html" == commands.page(around)
    commands.copy_vault(around / "Music", around / "Again")
    assert '"vaults":["Again","Music"]' in (around / ".qaudio" / "library.js").read_text("utf-8")
    commands.copy_vault(around / "Again", tmp_path / "Elsewhere", move=True)
    assert '"vaults":["Music"]' in (around / ".qaudio" / "library.js").read_text("utf-8")
    shutil.rmtree(around / "Music")
    assert commands.page_above(around) is None and os.listdir(around) == []
