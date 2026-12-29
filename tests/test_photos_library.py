"""An existing qfoto library comes into the box whole (Phase1-QfotoIntegration, D5, R4)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
from photo_family import Family

from caixa import photos
from caixa.box import Box
from caixa.collectors.base import Cancelled, Progress
from caixa.collectors.inputs import InputError
from caixa.collectors.photos import Photos


def quiet(step: Progress) -> None:
    pass


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Our Family")


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory, photo_family: Family) -> Path:
    from qfoto import commands
    from qfoto.library import Library

    root = tmp_path_factory.mktemp("made") / "My photos"
    commands.take_in(root, photo_family.folder, time_zone="UTC")
    with Library.open(root) as library, library.database as database:
        for kind, table, name in (("album", "cx_album", "Best"), ("album", "cx_album", "Trips")):
            database.execute(
                f"INSERT INTO {table} (album_kind, album_name, created_at) VALUES (?, ?, '2026-01-01T00:00:00Z')",
                (kind, name),
            )
        database.execute(
            "INSERT INTO cx_smart_album (album_name, query, created_at) VALUES ('Ana', 'person:Ana', '2026-01-01T00:00:00Z')"
        )
    return root


@pytest.fixture
def library(made: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(made, tmp_path / "My photos"))


def about(root: Path) -> Any:
    from qfoto import commands

    return commands.about(root)


def videos(box: Box) -> int:
    from qvideo import commands

    return len(commands.videos(box.root / "Video/Home Videos"))


def came_whole(box: Box, what: Any) -> bool:
    """Whether all of a library is in the box: its photos and albums in `Photos/`, and its videos in `Video/`."""
    now = about(photos.root(box))
    kept = ("photos", "clips", "people", "albums", "smart_albums", "street_maps")
    return (
        all(getattr(now, one) == getattr(what, one) for one in kept)
        and now.videos == 0
        and videos(box) == what.videos > 0
    )


def test_the_preview_says_what_comes_with_it(box: Box, library: Path) -> None:
    said, what = Photos().preview(library, {}, box), about(library)
    assert said.items == what.photos + what.videos
    assert said.first and said.last and said.first <= said.last
    notes = "\n".join(said.warnings)
    assert "qfoto library" in notes and "2 albums" in notes and "1 smart album" in notes
    assert "It takes " in notes and " MB" in notes
    assert "cannot be undone" not in notes and not (box.root / "Photos").exists()
    notes = "\n".join(Photos().preview(library, {"move": True}, box).warnings)
    assert "will not be where it is now" in notes and "cannot be undone" in notes


def test_without_room_it_says_first_what_it_found(
    box: Box, library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from qfoto import copying

    little = shutil.disk_usage(box.root)._replace(free=5000)
    monkeypatch.setattr(copying.shutil, "disk_usage", lambda _: little)
    said, what = Photos().preview(library, {}, box), about(library)
    assert said.items == what.photos + what.videos and said.first and said.last
    assert "is a qfoto library" in said.warnings[0] and "2 albums" in said.warnings[0]
    assert "not enough room" in said.blocked and " MB, and the box's disk has 5 KB free." in said.blocked
    assert "needs none" in said.blocked and "go back" in said.blocked
    with pytest.raises(InputError, match="not enough room for this qfoto library.*needs none"):
        Photos().run(box, library, {}, quiet)
    assert not Photos().preview(library, {"move": True}, box).blocked
    monkeypatch.setattr(copying, "_same_disk", lambda *_: False)
    for move in (False, True):
        blocked = Photos().preview(library, {"move": move}, box).blocked
        assert "not enough room" in blocked and "needs none" not in blocked
    assert not (box.root / "Photos").exists() and library.exists()


def test_it_comes_whole(box: Box, library: Path) -> None:
    what = about(library)
    result = Photos().run(box, library, {}, quiet)
    assert came_whole(box, what) and about(library) == what
    assert result.inserted == what.photos + what.videos and result.originals_removed == 0
    assert "`Photos/`" in (box.root / "README.md").read_text("utf-8")


def test_moved_it_is_only_in_the_box(box: Box, library: Path) -> None:
    what = about(library)
    result = Photos().run(box, library, {"move": True}, quiet)
    assert not library.exists() and came_whole(box, what)
    assert result.originals_removed == result.inserted > 0


def test_one_in_use_is_refused(box: Box, library: Path) -> None:
    from qfoto.library import Library

    with Library.open(library):
        with pytest.raises(InputError, match="Another qfoto"):
            Photos().preview(library, {}, box)
        with pytest.raises(InputError, match="Another qfoto"):
            Photos().run(box, library, {}, quiet)
    assert not (box.root / "Photos").exists()


def test_stopped_it_goes_on_and_nothing_else_comes_in_between(
    box: Box, library: Path, photo_family: Family
) -> None:
    def stop(step: Progress) -> None:
        if step.stage == "importing" and step.current:
            raise Cancelled()

    with pytest.raises(Cancelled):
        Photos().run(box, library, {"workers": 1}, stop)
    assert (box.root / "Photos").is_dir() and not photos.there(box)
    with pytest.raises(InputError, match="was stopped"):
        Photos().preview(photo_family.folder, {}, box)
    with pytest.raises(InputError, match="was stopped"):
        Photos().run(box, photo_family.folder, {}, quiet)
    Photos().run(box, library, {}, quiet)
    assert came_whole(box, about(library))


def test_into_a_box_with_photos_it_comes_as_a_folder_of_photos(
    box: Box, library: Path, photo_family: Family, tmp_path: Path
) -> None:
    few = tmp_path / "few"
    few.mkdir()
    for file in sorted(photo_family.folder.rglob("*.jpg"))[:12]:
        shutil.copy2(file, few / file.name)
    Photos().run(box, few, {}, quiet)
    before = about(photos.root(box)).photos
    said = Photos().preview(library, {}, box)
    notes = "\n".join(said.warnings)
    assert "has photos already" in notes and "2 albums" in notes and "do not come" in notes
    result = Photos().run(box, library, {}, quiet)
    after = about(photos.root(box))
    assert result.inserted == said.items > 0 and after.videos == 0
    assert after.photos + videos(box) == before + result.inserted
    assert after.albums == 0 == after.smart_albums
