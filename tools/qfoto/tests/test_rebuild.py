"""Making the database again from the files."""

from __future__ import annotations

import os
import shutil
import sqlite3
from pathlib import Path

import pytest
from dump import dump
from photo_family import Family

from qfoto import cli, intake, library as libraries, rebuild
from qfoto.errors import QfotoError
from qfoto.library import Library
from qfoto.scan import scan


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory, family: Family) -> Path:
    """A library of the whole family. Copy it before changing anything."""
    root = tmp_path_factory.mktemp("rebuild") / "library"
    with Library.create(root, time_zone="America/New_York") as library:
        assert not intake.take_in(library, family.folder).of("failed")
    return root


@pytest.fixture
def root(whole: Path, tmp_path: Path) -> Path:
    return shutil.copytree(whole, tmp_path / "library", copy_function=shutil.copy2)


def contents(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and ".qfoto/data" not in str(path) and ".qfoto/logs" not in str(path)
        # (photos are numbered anew, in the order of their folders)
        and ".qfoto/gallery/data" not in str(path)
    }


def test_the_database_made_again_is_the_same(root: Path) -> None:
    with Library.open(root) as library:
        before = dump(library.database)
        named = library.config.library_id
    files = contents(root)
    assert any(row.get("converted_from") == "heic" for row in before["cx_photo"])
    assert any(row.get("converted_from") == "tif" for row in before["cx_photo"])
    os.remove(root / ".qfoto/data/qfoto.db")
    with pytest.raises(QfotoError, match="(?s)is gone.*qfoto rebuild"):
        Library.open(root)
    report = rebuild.rebuild(root, workers=2)
    assert not report.failed and not report.stopped
    with Library.open(root) as library:
        assert dump(library.database) == before
        ask = "SELECT library_id FROM cx_library"
        assert library.database.execute(ask).fetchone() == (named,)
        assert contents(root) == files
        assert not scan(library).changed
    assert sorted(os.listdir(root / ".qfoto/data")) == ["qfoto.db"]


def test_a_broken_database_is_said_and_made_again(root: Path) -> None:
    path = root / ".qfoto/data/qfoto.db"
    path.write_bytes(b"not a database at all" * 500)
    with pytest.raises(QfotoError, match="(?s)is broken.*qfoto rebuild"):
        Library.open(root)
    assert cli.main(["rebuild", str(root)]) == 0
    with Library.open(root) as library:
        assert library.database.execute("SELECT count(*) FROM cx_photo").fetchone()[0] > 30


def test_the_old_database_stays_until_the_new_one_is_complete(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = root / ".qfoto/data/qfoto.db"
    before = path.read_bytes()
    assert rebuild.rebuild(root, workers=1, cancelled=lambda: True).stopped
    assert path.read_bytes() == before

    def broken(*given: object) -> None:
        raise sqlite3.OperationalError("disk I/O error")

    with monkeypatch.context() as during:
        during.setattr("qfoto.rows.set_reading", broken)
        with pytest.raises(sqlite3.OperationalError):
            rebuild.rebuild(root)
    assert path.read_bytes() == before
    with Library.open(root) as library:  # and what was left behind harms nothing
        assert dump(library.database)
    assert not rebuild.rebuild(root).stopped
    assert sorted(os.listdir(root / ".qfoto/data")) == ["qfoto.db"]


def test_changes_not_yet_folded_in_never_meet_the_new_database(root: Path) -> None:
    """After a crash SQLite's side files are there; they belong to the old database only."""
    path = root / ".qfoto/data/qfoto.db"
    database = sqlite3.connect(path)
    database.execute("PRAGMA journal_mode = WAL")
    database.execute("UPDATE cx_photo SET cx_caption = 'only in the side file'")
    database.commit()
    sides = {end: path.with_name(path.name + end).read_bytes() for end in ("-wal", "-shm")}
    database.close()
    for end, data in sides.items():
        path.with_name(path.name + end).write_bytes(data)
    rebuild.rebuild(root)
    with Library.open(root) as library:
        ask = "SELECT count(*) FROM cx_photo WHERE cx_caption = 'only in the side file'"
        assert library.database.execute(ask).fetchone() == (0,)
        assert library.database.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def test_a_folder_without_a_library(tmp_path: Path) -> None:
    with pytest.raises(QfotoError, match="no qfoto library"):
        rebuild.rebuild(tmp_path)
    assert libraries.FOLDER not in os.listdir(tmp_path)


def test_a_copy_of_a_converted_photo_says_what_it_was_made_from(root: Path, tmp_path: Path) -> None:
    """Taken in by another library, it is the same JPEG, made from the same HEIC."""
    ask = "SELECT original_sha256, converted_from FROM cx_photo WHERE converted_from = 'heic'"
    with Library.open(root) as library:
        path, *_ = library.database.execute(ask.replace("original_sha256", "file_path")).fetchone()
        with Library.create(tmp_path / "other") as other:
            intake.take_in(other, root / path)
            [same] = other.database.execute(ask).fetchall()
        assert same in library.database.execute(ask).fetchall()
