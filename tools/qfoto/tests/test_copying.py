"""Bringing a whole library into another folder, as it is."""

from __future__ import annotations

import errno
import os
import shutil
from collections import namedtuple
from pathlib import Path
from typing import Any

import pytest
from photo_family import Family

from qfoto import commands, copying
from qfoto.commands import Busy, QfotoError
from qfoto.library import COPIED, Library


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory, family: Family) -> Path:
    """A library with albums, a people file and a file that is no photo."""
    root = tmp_path_factory.mktemp("made") / "My photos"
    commands.take_in(root, family.folder, time_zone="UTC")
    with Library.open(root) as library, library.database as database:
        database.execute(
            "INSERT INTO cx_album (album_kind, album_name, created_at) VALUES ('album', 'Best', '2026-01-01T00:00:00Z')"
        )
        database.execute(
            "INSERT INTO cx_smart_album (album_name, query, created_at) VALUES ('Ana', 'person:Ana', '2026-01-01T00:00:00Z')"
        )
    commands.write_people(root, [commands.Person("Ana S.", ("Ana Silva",))])
    (root / "notes").mkdir()
    (root / "notes" / "to do.txt").write_text("scan the slides")
    (root / ".hidden").write_text("not looked at")
    return root


@pytest.fixture
def source(made: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(made, tmp_path / "My photos"))


def files(root: Path) -> dict[str, tuple[bytes, int]]:
    """All of a library but what is only of the moment."""
    return {
        str(one.relative_to(root)): (one.read_bytes(), one.stat().st_mtime_ns)
        for one in root.rglob("*")
        if one.is_file()
        and one.name not in ("lock", ".hidden", COPIED, "qfoto.db")
        and "logs" not in one.parts
    }


def held(root: Path) -> list[Any]:
    with Library.open(root, read_only=True) as library:
        ask = library.database.execute
        columns = [
            name
            for (_, name, *_rest) in ask("PRAGMA table_info(cx_photo)")
            if name != "last_seen_at"
        ]
        return [
            *ask(f"SELECT {', '.join(columns)} FROM cx_photo ORDER BY photo_id"),
            *ask("SELECT * FROM cx_photo_status ORDER BY photo_id"),
            *ask("SELECT * FROM cx_album"),
            *ask("SELECT * FROM cx_smart_album"),
        ]


def test_it_comes_as_it_is_and_nothing_is_read_again(source: Path, tmp_path: Path) -> None:
    root, before = tmp_path / "box" / "Photos", files(source)
    told: list[tuple[int, int, str]] = []
    copied = commands.copy_library(source, root, progress=lambda *step: told.append(step))
    assert files(source) == before and (source / ".hidden").is_file()
    there = files(root)
    assert there.keys() == before.keys() and copied.files >= len(before)
    for name in ("index.html", ".qfoto/gallery/data/manifest.js"):
        del before[name]  # (the gallery's title is the folder's name)
    for name in before:  # the photos to the nanosecond: it is how qfoto knows they are the same
        assert there[name][0] == before[name][0], name
        if not name.startswith(".qfoto"):
            assert there[name] == before[name]
    assert held(root) == held(source)  # with the moment each was read, and its number
    assert commands.about(root) == commands.about(source)
    assert commands.about(root).albums == 1 == commands.about(root).smart_albums
    report = commands.scan(root)
    assert not (report.added or report.changed or report.missing)
    assert not copied.failed and not copied.stopped and not copied.renamed
    assert told[-1][0] == told[-1][1] and copied.originals_removed == 0


def test_a_dry_run_only_says_what_comes(source: Path, tmp_path: Path) -> None:
    said = commands.copy_library(source, tmp_path / "Photos", dry_run=True)
    assert said.files > 50 and said.bytes > 100_000 and not said.renamed
    assert not (tmp_path / "Photos").exists()
    assert commands.copy_library(source, tmp_path / "Photos", move=True, dry_run=True).renamed


def test_a_library_in_use_is_left_alone(source: Path, tmp_path: Path) -> None:
    with Library.open(source):
        for dry_run in (True, False):
            with pytest.raises(Busy):
                commands.copy_library(source, tmp_path / "Photos", dry_run=dry_run)
    assert not (tmp_path / "Photos").exists()


def test_stopped_it_is_no_library_yet_and_goes_on_from_there(source: Path, tmp_path: Path) -> None:
    root = tmp_path / "Photos"
    asked: list[int] = []

    def stop() -> bool:
        asked.append(1)
        return len(asked) > 2

    copied = commands.copy_library(source, root, workers=1, cancelled=stop)
    assert copied.stopped and not Library.exists(root)
    there = {name: moment for name, (_, moment) in files(root).items()}
    numbers = {name: (root / name).stat().st_ino for name in there}
    assert 0 < len(there) < len(files(source))
    for dry_run in (True, False):  # nothing else comes in between
        with pytest.raises(QfotoError, match="was stopped"):
            commands.take_in(root, source, dry_run=dry_run)
    copied = commands.copy_library(source, root)
    assert not copied.stopped and held(root) == held(source)
    kept = [
        name for name in numbers if not name.startswith((".qfoto/gallery", ".qfoto/index", "index"))
    ]
    assert kept and all(
        (root / name).stat().st_ino == numbers[name] for name in kept
    )  # not copied again
    assert not (root / ".qfoto/incoming").exists()


def test_a_move_on_the_same_disk_renames_the_folder(source: Path, tmp_path: Path) -> None:
    before, number = held(source), source.stat().st_ino
    root = tmp_path / "Photos"
    root.mkdir()
    (root / ".DS_Store").write_bytes(b"the Finder's")
    copied = commands.copy_library(source, root, move=True)
    assert copied.renamed and root.stat().st_ino == number and not source.exists()
    assert held(root) == before


def test_a_move_to_another_disk_deletes_an_original_once_its_copy_is_checked(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def another_disk(*_: Any) -> None:
        raise OSError(errno.EXDEV, "Invalid cross-device link")

    monkeypatch.setattr(copying, "_rename", another_disk)
    photo = next(name for name in sorted(files(source)) if name.startswith("20"))
    real = copying.hash_of
    monkeypatch.setattr(
        copying, "hash_of", lambda one: "0" * 64 if one.stat().st_size == len(bad) else real(one)
    )
    bad = (source / photo).read_bytes()
    before = {name: said for name, (said, _) in files(source).items()}
    copied = commands.copy_library(source, tmp_path / "Photos", move=True)
    assert [name for name, _ in copied.failed] and photo in dict(copied.failed)
    for name, said in before.items():
        if name in dict(copied.failed):
            assert (source / name).read_bytes() == said
        elif name.startswith(".qfoto/"):
            assert (source / name).is_file()  # what is left there is still a library
        else:
            assert not (source / name).exists() and (tmp_path / "Photos" / name).is_file()
    assert copied.originals_removed > 20
    assert (source / ".hidden").is_file()  # (qfoto does not look at hidden files)


def test_what_cannot_be_is_said_before_anything_begins(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    taken = tmp_path / "taken"
    taken.mkdir()
    (taken / "mine.jpg").write_bytes(b"mine")
    for to in (taken, source, source / "inside", tmp_path):
        with pytest.raises(QfotoError):
            commands.copy_library(source, to)
    with pytest.raises(QfotoError, match="no qfoto library"):
        commands.copy_library(taken, tmp_path / "Photos")
    assert os.listdir(taken) == ["mine.jpg"] and not (tmp_path / "Photos").exists()


def test_without_room_a_dry_run_says_how_much_there_is(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "Photos"
    Usage = namedtuple("Usage", "total used free")
    monkeypatch.setattr(copying.shutil, "disk_usage", lambda _: Usage(100_000, 97_000, 3_000))
    said = commands.copy_library(source, root, dry_run=True)
    assert said.needed == said.bytes > said.free == 3_000
    moved = commands.copy_library(source, root, move=True, dry_run=True)
    assert moved.renamed and moved.needed == 0 and moved.bytes == said.bytes
    with pytest.raises(QfotoError, match=r"needs [\d.]+ (KB|MB), and .* has 3 KB free\. To move") as refused:
        commands.copy_library(source, root)
    assert "same disk" in str(refused.value)
    monkeypatch.setattr(copying, "_same_disk", lambda *_: False)
    for move in (False, True):
        assert not commands.copy_library(source, root, move=move, dry_run=True).renamed
        with pytest.raises(QfotoError, match="not enough room") as refused:
            commands.copy_library(source, root, move=move)
        assert "To move" not in str(refused.value)
    assert not root.exists() and (source / "index.html").exists()


@pytest.mark.parametrize("stopped", [False, True])
def test_it_can_be_put_back(source: Path, tmp_path: Path, stopped: bool) -> None:
    root, kept = tmp_path / "Photos", tmp_path / "kept"
    commands.keep(root, kept)
    copied = commands.copy_library(source, root, workers=1, cancelled=lambda: stopped)
    assert copied.stopped == stopped
    commands.came_in(root, kept)
    assert root.exists()
    commands.put_back(root, kept)
    assert not root.exists()


def test_what_a_person_put_there_since_stays(source: Path, tmp_path: Path) -> None:
    root, kept = tmp_path / "Photos", tmp_path / "kept"
    commands.keep(root, kept)
    commands.copy_library(source, root)
    commands.came_in(root, kept)
    (root / "notes" / "mine.txt").write_text("since")
    commands.put_back(root, kept)
    assert [str(one.relative_to(root)) for one in (root / "notes").iterdir()] == ["notes/mine.txt"]
    assert commands.about(root).photos == 0
