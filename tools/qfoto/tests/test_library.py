"""A library: its folder, one qfoto at a time, and one ordinary file when it is done."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from photo_family import draw

from qfoto import schema, serve
from qfoto.cli import main
from qfoto.errors import QfotoError
from qfoto.library import Library


def test_a_new_library_has_its_folder_settings_and_database(tmp_path: Path) -> None:
    with Library.create(tmp_path / "Photos") as library:
        assert library.database.execute("PRAGMA foreign_keys").fetchone() == (1,)
        row = library.database.execute(
            "SELECT library_id, schema_version, created_by_app FROM cx_library"
        ).fetchone()
        assert row == (library.config.library_id, schema.VERSION, "qfoto")
    folder = tmp_path / "Photos" / ".qfoto"
    assert (folder / "library.yaml").is_file()
    assert sorted(p.name for p in (folder / "data").iterdir()) == ["qfoto.db"]


def test_open_finds_it_again_and_says_when_it_is_not_there(tmp_path: Path) -> None:
    with Library.create(tmp_path) as made:
        name = made.config.library_id
    with Library.open(tmp_path) as again:
        assert again.config.library_id == name
    with pytest.raises(QfotoError, match="no qfoto library"):
        Library.open(tmp_path / "elsewhere")
    with pytest.raises(QfotoError, match="already"):
        Library.create(tmp_path)


def test_a_folder_that_already_has_photos_is_left_as_it_is_filed(tmp_path: Path) -> None:
    (tmp_path / "trip").mkdir()
    (tmp_path / "trip" / "a.jpg").write_bytes(b"x")
    with Library.create(tmp_path) as library:
        assert library.config.file_undated is False
    with Library.create(tmp_path / "new") as library:
        assert library.config.file_undated is True


def test_a_second_qfoto_waits_its_turn(tmp_path: Path) -> None:
    with Library.create(tmp_path):
        with pytest.raises(QfotoError, match="Another qfoto"):
            Library.open(tmp_path)
        with Library.open(tmp_path, read_only=True) as looking:
            assert looking.database.execute("SELECT count(*) FROM cx_photo").fetchone() == (0,)
    Library.open(tmp_path).close()


def test_a_crash_leaves_no_lock_behind_and_loses_nothing(tmp_path: Path) -> None:
    Library.create(tmp_path).close()
    program = (
        "import os, sys\nfrom qfoto.library import Library\n"
        "library = Library.open(sys.argv[1])\n"
        "library.database.execute(\"INSERT INTO cx_person (person_name) VALUES ('Rosa')\")\n"
        "library.database.commit()\nos._exit(9)\n"
    )
    assert subprocess.run([sys.executable, "-c", program, str(tmp_path)]).returncode == 9
    with Library.open(tmp_path) as library:
        assert library.database.execute("SELECT person_name FROM cx_person").fetchall() == [
            ("Rosa",)
        ]
    assert sorted(p.name for p in (tmp_path / ".qfoto" / "data").iterdir()) == ["qfoto.db"]


def test_when_done_any_program_can_open_the_file_from_a_read_only_folder(tmp_path: Path) -> None:
    with Library.create(tmp_path) as library:
        library.database.execute("INSERT INTO cx_person (person_name) VALUES ('Rosa')")
        library.database.commit()
    data = tmp_path / ".qfoto" / "data"
    assert (data / "qfoto.db").read_bytes()[18:20] == b"\x01\x01"  # not in write-ahead mode
    data.chmod(0o555)
    try:
        with sqlite3.connect(f"file:{data / 'qfoto.db'}?mode=ro", uri=True) as plain:
            assert plain.execute("SELECT person_name FROM cx_person").fetchall() == [("Rosa",)]
        with Library.open(tmp_path, read_only=True) as library:
            assert library.database.execute("SELECT count(*) FROM cx_person").fetchone() == (1,)
    finally:
        data.chmod(0o755)


def test_an_older_library_is_brought_up_when_it_is_opened_to_work_on(tmp_path: Path) -> None:
    Library.create(tmp_path).close()
    path = tmp_path / ".qfoto" / "data" / "qfoto.db"
    path.unlink()
    with sqlite3.connect(path) as old:
        schema.migrate(old, up_to=1)
    old.close()
    with Library.open(tmp_path) as library:
        assert schema.version_of(library.database) == schema.VERSION


@pytest.mark.skipif(os.name == "nt", reason="names on Windows")
def test_a_folder_with_marks_in_its_name(tmp_path: Path) -> None:
    root = tmp_path / "Família #1 100%?"
    Library.create(root).close()
    with Library.open(root, read_only=True) as library:
        assert library.root == root.resolve()


# --- a library that is not qfoto's ---


def contents(folder: Path) -> dict[str, bytes]:
    return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def theirs(root: Path, settings: bool, database: str | None = "same") -> Path:
    """A Master Folder with a hidden folder that another program made, by the same rules."""
    (root / "2020").mkdir(parents=True)
    draw("a photo").save(root / "2020" / "one.jpg")
    folder = root / ".qfoto"
    if database == "same":
        Library.create(root).close()
        with sqlite3.connect(folder / "data" / "qfoto.db") as other:
            other.execute("UPDATE cx_library SET created_by_app = 'Another'")
            other.commit()  # and as many programs leave it:
            assert other.execute("PRAGMA journal_mode = WAL").fetchone() == ("wal",)
        other.close()
    elif database == "its own":
        (folder / "data").mkdir(parents=True)
        with sqlite3.connect(folder / "data" / "qfoto.db") as other:
            other.execute("CREATE TABLE photos (id INTEGER)")
        other.close()
        (folder / "library.yaml").write_text("theme: dark\n")
    (folder / "thumbs").mkdir(parents=True, exist_ok=True)
    (folder / "thumbs" / "1.jpg").write_bytes(b"theirs")
    if not settings:
        (folder / "library.yaml").unlink(missing_ok=True)
    return root


@pytest.mark.parametrize("command", ["import", "import --dry-run", "scan", "rebuild", "serve"])
@pytest.mark.parametrize(
    "settings, database",
    [(True, "same"), (True, "its own"), (False, "same"), (False, "its own"), (False, None)],
)
def test_what_another_program_made_is_left_as_it_is(
    tmp_path: Path,
    command: str,
    database: str | None,
    settings: bool,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(serve.Server, "serve_forever", lambda self: None)
    root = theirs(tmp_path / "photos", settings, database)
    before = contents(root)
    name, *more = command.split()
    (tmp_path / "in").mkdir()
    draw("another").save(tmp_path / "in" / "two.jpg")
    words = [str(tmp_path / "in"), "--to"] if name == "import" else []
    assert main([name, *words, str(root), *more]) == 2
    said = capsys.readouterr()
    assert ".qfoto" in said.err or "no qfoto library" in said.err
    assert "Making a new library" not in said.out
    if settings and database == "same":
        assert "made by Another" in said.err
    assert contents(root) == before


@pytest.mark.parametrize("left", ["nothing", "an empty database", "a database"])
def test_a_library_only_begun_is_begun_anew(tmp_path: Path, left: str) -> None:
    folder = tmp_path / ".qfoto"
    if left == "a database":
        Library.create(tmp_path).close()
        (folder / "library.yaml").unlink()
    else:
        (folder / "data").mkdir(parents=True)
        if left == "an empty database":
            (folder / "data" / "qfoto.db").touch()
    (folder / ".DS_Store").write_bytes(b"Finder's")
    with Library.create(tmp_path) as library:
        [(name,)] = library.database.execute("SELECT library_id FROM cx_library").fetchall()
        assert name == library.config.library_id


def test_a_library_that_lost_its_settings_is_not_begun_anew(tmp_path: Path) -> None:
    with Library.create(tmp_path) as library:
        library.database.execute("INSERT INTO cx_person (person_name) VALUES ('Rosa')")
        library.database.commit()
    (tmp_path / ".qfoto" / "albums.yaml").write_text("- album: Ours\n")
    (tmp_path / ".qfoto" / "library.yaml").unlink()
    before = contents(tmp_path)
    with pytest.raises(QfotoError, match="settings"):
        Library.create(tmp_path)
    assert contents(tmp_path) == before
