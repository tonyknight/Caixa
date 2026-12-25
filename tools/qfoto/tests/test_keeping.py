"""Keeping what a library knows before an import, and putting it back (for a program with an undo)."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

import pytest
from photo_family import Family

from qfoto import commands
from qfoto.commands import Person
from qfoto.library import Library


def seen(root: Path) -> dict[str, str]:
    """Every file a person can see, and the thumbnails and faces."""
    if not root.is_dir():
        return {}
    return {
        str(file.relative_to(root)): hashlib.sha256(file.read_bytes()).hexdigest()
        for file in root.rglob("*")
        if file.is_file()
        and (".qfoto" not in file.parts or file.relative_to(root).parts[1] in ("thumbs", "faces"))
    }


@pytest.fixture
def halves(tmp_path: Path, family: Family) -> tuple[Path, Path]:
    """The made-up photos, as two folders."""
    files = sorted(one for one in family.folder.rglob("*") if one.is_file())
    for number, file in enumerate(files):
        beside = file.with_suffix("")
        half = "one" if sum(str(beside).encode()) % 2 else "two"
        place = tmp_path / half / file.relative_to(family.folder)
        place.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, place)
    return tmp_path / "one", tmp_path / "two"


def test_a_library_is_as_it_was(tmp_path: Path, halves: tuple[Path, Path]) -> None:
    root, kept = tmp_path / "photos", tmp_path / "kept"
    commands.take_in(root, halves[0], time_zone="UTC")
    name = commands.people(root)[0].name
    commands.write_people(root, [Person("Someone", (name,), "../someone.html")])
    before, about = seen(root), commands.about(root)
    settings = (root / ".qfoto/library.yaml").read_bytes()
    commands.keep(root, kept)
    came = commands.take_in(root, halves[1])
    assert commands.came_in(root, kept) == len(came.of("transferred")) > 10
    assert seen(root) != before
    # What is done since goes with it.
    commands.write_people(root, [])
    (root / ".qfoto/library.yaml").write_bytes(settings + b"\n# changed since\n")
    assert commands.put_back(root, kept) == len(came.of("transferred"))
    assert seen(root) == before and commands.about(root) == about
    assert (root / ".qfoto/library.yaml").read_bytes() == settings
    assert "Someone" in {one.name for one in commands.people(root)}
    assert commands.scan(root).added == [] == commands.scan(root).missing
    # And the same photos can come in again.
    assert len(commands.take_in(root, halves[1]).of("transferred")) == len(came.of("transferred"))


def test_a_library_that_was_not_there_goes_whole(tmp_path: Path, family: Family) -> None:
    root, kept = tmp_path / "photos", tmp_path / "kept"
    commands.keep(root, kept)
    assert not root.exists()
    commands.take_in(root, family.folder, time_zone="UTC")
    (root / ".DS_Store").write_bytes(b"the Finder's")
    commands.came_in(root, kept)
    commands.put_back(root, kept)
    assert not root.exists()


def test_only_what_the_import_brought_is_deleted(tmp_path: Path, halves: tuple[Path, Path]) -> None:
    root, kept = tmp_path / "photos", tmp_path / "kept"
    by_hand = [one for one in sorted(halves[1].rglob("*.jpg")) if one.stat().st_size > 5000][:2]
    # One was in the folder before, unknown to qfoto; one is put there after the import.
    commands.take_in(root, halves[0], time_zone="UTC")
    (root / "mine").mkdir()
    shutil.copy2(by_hand[0], root / "mine" / "before.jpg")
    before = seen(root)
    commands.keep(root, kept)
    for file in by_hand:
        file.unlink()
    commands.take_in(root, halves[1])
    commands.came_in(root, kept)
    shutil.copytree(root / "mine", tmp_path / "mine")
    (root / "mine" / "after.jpg").write_bytes(
        (tmp_path / "mine" / "before.jpg").read_bytes() + b"\0" * 7
    )
    (root / "notes.txt").write_text("mine")
    commands.scan(root)
    commands.put_back(root, kept)
    assert (root / "notes.txt").read_text() == "mine"
    for name in ("before.jpg", "after.jpg"):
        assert (root / "mine" / name).is_file()
    for path, held in before.items():
        if not path.startswith((".qfoto", "index")):
            assert seen(root)[path] == held
    with Library.open(root) as library:
        there = {path for (path,) in library.database.execute("SELECT file_path FROM cx_photo")}
    assert {"mine/before.jpg", "mine/after.jpg"} <= there
    assert there == {
        path
        for path in seen(root)
        if not path.startswith((".qfoto", "index")) and path[-3:] not in ("txt", "xmp")
    }


def test_files_a_person_put_there_keep_the_library(tmp_path: Path, family: Family) -> None:
    root, kept = tmp_path / "photos", tmp_path / "kept"
    commands.keep(root, kept)
    commands.take_in(root, family.folder, time_zone="UTC")
    commands.came_in(root, kept)
    (root / "mine.txt").write_text("a person's own")
    commands.put_back(root, kept)
    assert (root / "mine.txt").read_text() == "a person's own"
    assert commands.about(root).photos == 0


def test_photos_that_moved_since_are_found(tmp_path: Path, halves: tuple[Path, Path]) -> None:
    root, kept = tmp_path / "photos", tmp_path / "kept"
    commands.take_in(root, halves[0], time_zone="UTC")
    before = seen(root)
    commands.keep(root, kept)
    brought = commands.take_in(root, halves[1]).of("transferred")
    commands.came_in(root, kept)
    (root / "best").mkdir()
    os.replace(root / brought[0].destination, root / "best" / "one.jpg")
    os.remove(root / ".qfoto/data/qfoto.db")
    commands.rebuild(root)  # (every photo has another number now)
    commands.put_back(root, kept)
    assert seen(root) == before


def test_stopped_half_way_it_is_put_back_by_asking_again(
    tmp_path: Path, halves: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    root, kept = tmp_path / "photos", tmp_path / "kept"
    commands.take_in(root, halves[0], time_zone="UTC")
    before = seen(root)
    commands.keep(root, kept)
    commands.take_in(root, halves[1])
    commands.came_in(root, kept)
    monkeypatch.setattr(Library, "put_in_place", lambda self: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        commands.put_back(root, kept)
    monkeypatch.undo()
    commands.put_back(root, kept)
    assert seen(root) == before
