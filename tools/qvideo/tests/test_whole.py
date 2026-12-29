"""A whole vault in another folder: complete, checked, and nothing read again (`copy_vault`)."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

import pytest
from video_family import Family

from qvideo import commands, reading, whole
from qvideo.changes import Keeper
from qvideo.commands import QvideoError
from qvideo.vault import Vault


@pytest.fixture(scope="module")
def made(family: Family, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A vault that somebody has used. Read-only."""
    root = tmp_path_factory.mktemp("made") / "My videos"
    commands.take_in(root, family.home, purpose="home")
    commands.say(root, people=["Ana Cruz"], subjects=["Lake House"], none=["Ana & Teo"])
    commands.write_people(
        root,
        [commands.Person("Rui Prado", ("R. Prado",), "../People/Rui.html")],
        commands.Back("My box", "../index.html"),
    )
    first = commands.videos(root)[0].fingerprint[:16]
    when = "2026-12-01T10:00:00.000Z"
    code, _ = Keeper(root).do(
        json.dumps({"stars": {first: [when, 5]}, "plays": [[first, when]]}).encode()
    )
    assert code == 200 and commands.videos(root)[0].stars == 5
    (root / "Playlists").mkdir(exist_ok=True)
    (root / "Playlists" / "Evening.json").write_text(
        json.dumps({"playlist": {"title": "Evening", "track": [{"identifier": f"qvideo:{first}"}]}})
    )
    commands.scan(root)
    return root


@pytest.fixture
def mine(made: Path, tmp_path: Path) -> Path:
    shutil.copytree(made, tmp_path / "from" / "My videos")
    return tmp_path / "from" / "My videos"


def films(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and ".qvideo" not in path.parts and path.name != "index.html"
    }


def held(root: Path) -> Any:
    said = commands.about(root)
    return (
        said.id,
        said.videos,
        said.people,
        said.subjects,
        said.unanswered,
        said.playlists,
        said.years,
        said.missing,
    )


def test_it_comes_whole_and_nothing_is_read(
    made: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before, told = films(made), []

    def never(_workers: object, items: list[object], *_: object) -> Any:
        assert not items, "something was read again"
        return iter(())

    monkeypatch.setattr(reading, "fingerprints", never)
    to = tmp_path / "Box" / "Video" / "Family"
    said = commands.copy_vault(made, to, dry_run=True)
    assert (
        said.files > len(before)
        and 0 < said.needed == said.bytes < said.free
        and not to.parent.exists()
    )
    said = commands.copy_vault(made, to, progress=lambda *how: told.append(how))
    assert not said.failed and not said.stopped and not said.renamed
    assert films(to) == before == films(made) and held(to) == held(made)
    assert {what for what, *_ in told} >= {"copying"} and told[-1][1] == told[-1][2] or told
    assert all(
        0 <= done <= total == said.bytes for what, total, done, _ in told if what == "copying"
    )
    assert commands.videos(to) == commands.videos(made)
    assert "<title>Family</title>" in (to / "index.html").read_text(
        "utf-8"
    )  # called as its folder is
    assert commands.about(to).title == "Family" and commands.about(to).kind == "Home videos"
    assert not commands.scan(to)
    with pytest.raises(QvideoError, match="already a qvideo vault"):
        commands.copy_vault(made, to)


def test_a_move_on_one_disk_renames_the_folder(mine: Path, tmp_path: Path) -> None:
    before, was = films(mine), held(mine)
    to = tmp_path / "Video" / "Music"
    assert commands.copy_vault(mine, to, move=True, dry_run=True).needed == 0
    assert commands.copy_vault(mine, to, move=True).renamed
    assert films(to) == before and held(to) == was and not mine.exists()


def test_a_move_to_another_disk_deletes_what_was_checked(
    mine: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(whole, "_same_disk", lambda *_: False)
    before, was = films(mine), held(mine)
    (mine / ".hidden").write_text("not qvideo's")
    said = commands.copy_vault(mine, tmp_path / "Video" / "Music", move=True)
    assert said.originals_removed >= len(before) and films(tmp_path / "Video" / "Music") == before
    assert held(tmp_path / "Video" / "Music") == was
    assert [one.name for one in mine.iterdir()] == [".hidden"]


def test_stopped_it_is_no_vault_and_goes_on(made: Path, tmp_path: Path) -> None:
    to, asked = tmp_path / "Music", []

    def after_some() -> bool:
        asked.append(1)
        return len(asked) > 4

    said = commands.copy_vault(made, to, workers=1, cancelled=after_some)
    assert said.stopped and not Vault.exists(to) and 0 < len(films(to))
    came = {name: (to / name).stat().st_ino for name in films(to)}
    left = commands.copy_vault(made, to, dry_run=True)
    assert 0 < left.needed < left.bytes
    commands.copy_vault(made, to)
    assert films(to) == films(made) and held(to) == held(made)
    assert {
        name: (to / name).stat().st_ino for name in came
    } == came  # (those were not copied twice)


def test_stopped_at_the_very_end_it_goes_on_too(
    mine: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(whole, "_same_disk", lambda *_: False)
    to, before = tmp_path / "Music", films(mine)
    real = whole.scan.scan

    def cut_off(*_: object, **__: object) -> Any:
        raise KeyboardInterrupt

    monkeypatch.setattr(whole.scan, "scan", cut_off)
    with pytest.raises(KeyboardInterrupt):
        commands.copy_vault(mine, to, move=True)
    assert films(mine) == before  # nothing is deleted before all of it is there
    monkeypatch.setattr(whole.scan, "scan", real)
    assert commands.copy_vault(mine, to, move=True).originals_removed
    assert films(to) == before and not mine.exists()


def test_a_file_that_does_not_come_is_said_and_stays(
    mine: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(whole, "_same_disk", lambda *_: False)
    broken = commands.videos(mine)[0].path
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
        with pytest.raises(QvideoError, match=why):
            commands.copy_vault(made, to)
    with pytest.raises(QvideoError, match="cannot have another in it"):
        commands.copy_vault(made, mine / "Copy")
    with pytest.raises(QvideoError, match="no qvideo vault"):
        commands.copy_vault(full, tmp_path / "Music")
    with Vault.open(mine), pytest.raises(commands.Busy):
        commands.copy_vault(mine, tmp_path / "Music")
    few = shutil.disk_usage(tmp_path)._replace(free=1000)
    monkeypatch.setattr(whole.shutil, "disk_usage", lambda _: few)
    assert commands.copy_vault(made, tmp_path / "Music", dry_run=True).free == 1000
    with pytest.raises(QvideoError, match="not enough room"):
        commands.copy_vault(made, tmp_path / "Music")
    assert not (tmp_path / "Music").exists()


def test_of_a_folder_another_program_keeps_only_the_vault_comes(
    own_family: Family, tmp_path: Path
) -> None:
    root = own_family.music
    (root / "TV Library.tvlibrary").mkdir()
    (root / "TV Library.tvlibrary" / "Library.tvdb").write_text("its own")
    (root / "Cache").mkdir()
    (root / "Cache" / "1.itc").write_text("its own")
    commands.use_in_place(root, purpose="entertainment")
    before = films(root)
    with pytest.raises(QvideoError, match="copied, not moved"):
        commands.copy_vault(root, tmp_path / "Music", move=True)
    commands.copy_vault(root, tmp_path / "Music")
    came = films(tmp_path / "Music")
    assert not [one for one in came if "tvlibrary" in one or "Cache" in one]
    assert set(came) >= {one.path for one in commands.videos(root)}
    assert "[The Paper Lanterns] [Night Ferry] [1981].en.srt" in came  # (what belongs to a video)
    assert commands.about(tmp_path / "Music").in_place and held(tmp_path / "Music") == held(root)
    assert films(root) == before


def test_the_page_above_follows_and_is_there_for_one_too(mine: Path, tmp_path: Path) -> None:
    around = tmp_path / "Video"
    commands.copy_vault(mine, around / "Music")
    assert commands.page(around) is None  # qvideo itself makes none for one
    assert commands.page_above(around) == around / "index.html" == commands.page(around)
    commands.copy_vault(around / "Music", around / "Again")
    assert '"vaults":["Again","Music"]' in (around / ".qvideo" / "library.js").read_text("utf-8")
    commands.copy_vault(around / "Again", tmp_path / "Elsewhere", move=True)
    assert '"vaults":["Music"]' in (around / ".qvideo" / "library.js").read_text("utf-8")
    shutil.rmtree(around / "Music")
    assert commands.page_above(around) is None and os.listdir(around) == []
