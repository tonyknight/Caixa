"""Making the database again from the files."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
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


@pytest.mark.parametrize(
    "zone, language",
    [("Pacific/Kiritimati", "tr_TR.UTF-8"), ("America/St_Johns", "ja_JP.UTF-8"), ("UTC", "C")],
)
def test_the_same_library_on_any_computer(
    zone: str, language: str, whole: Path, family: Family, tmp_path: Path
) -> None:
    """The same folders, names and rows, whatever language and time zone the computer is set to."""
    root = tmp_path / "library"
    Library.create(root, time_zone="America/New_York").close()
    environment = {**os.environ, "TZ": zone, "LC_ALL": language, "LANG": language}
    order = [sys.executable, "-m", "qfoto", "import", str(family.folder), "--to", str(root)]
    ran = subprocess.run(order, env=environment, capture_output=True, text=True, encoding="utf-8")
    assert "files copied" in ran.stdout, ran.stderr
    with Library.open(root) as here, Library.open(whole) as there:
        assert dump(here.database) == dump(there.database)
    here_files, there_files = contents(root), contents(whole)
    assert here_files.keys() == there_files.keys()
    photos = [name for name in here_files if not name.startswith(".qfoto") and "/" in name]
    assert len(photos) > 40
    assert [name for name in photos if here_files[name] != there_files[name]] == []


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
    assert sorted(os.listdir(root / ".qfoto/data")) == ["clips.json", "qfoto.db"]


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
    assert sorted(os.listdir(root / ".qfoto/data")) == ["clips.json", "qfoto.db"]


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


def test_the_lasting_name_survives_an_edit_by_another_program(root: Path) -> None:
    def original(path: str) -> str:
        with Library.open(root, read_only=True) as library:
            ask = "SELECT original_sha256 FROM cx_photo WHERE file_path = ?"
            return str(library.database.execute(ask, (path,)).fetchone()[0])

    def edit(path: str, caption: str) -> None:
        written = f"-XMP-dc:Description={caption}"
        subprocess.run(["exiftool", "-q", "-overwrite_original", written, root / path], check=True)

    with Library.open(root) as library:
        ask = (
            "SELECT file_path FROM cx_photo WHERE original_sha256 = file_sha256"
            " AND file_name LIKE '%.jpg' ORDER BY file_path LIMIT 3"
        )
        first, second, third = (path for (path,) in library.database.execute(ask))
    before = [original(one) for one in (first, second, third)]
    for one in (first, second):
        edit(one, "Edited")
    with Library.open(root) as library:
        assert sorted(scan(library).changed) == sorted([first, second])
    kept = json.loads((root / ".qfoto/data/originals.json").read_text("utf-8"))
    assert {first, second} <= {path for path, _, _ in kept} and third not in {p for p, _, _ in kept}
    # One is moved, the other edited again, and the database is lost before a scan sees either.
    (root / "Elsewhere").mkdir()
    os.replace(root / first, root / "Elsewhere/renamed.jpg")
    edit(second, "Edited again")
    os.remove(root / ".qfoto/data/qfoto.db")
    assert not rebuild.rebuild(root, workers=2).failed
    assert [original(one) for one in ("Elsewhere/renamed.jpg", second, third)] == before
    # And again, from what the rebuild itself has written.
    os.remove(root / ".qfoto/data/qfoto.db")
    rebuild.rebuild(root, workers=2)
    assert [original(one) for one in ("Elsewhere/renamed.jpg", second, third)] == before


def test_originals_that_cannot_be_read_are_not_lost(root: Path) -> None:
    path = root / ".qfoto/data/originals.json"
    path.write_text("[[", "utf-8")
    with pytest.raises(QfotoError, match="originals.json"):
        rebuild.rebuild(root)
    assert path.read_text("utf-8") == "[["
