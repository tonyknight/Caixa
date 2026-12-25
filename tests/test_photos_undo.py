"""Undo of a photo import: the box is as it was, `Photos/` included (Phase1-QfotoIntegration, D6, R5)."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from fixtures import family
from photo_family import Family

from caixa import photos
from caixa.service import Service, ServiceError


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    yield made
    made.close()


@pytest.fixture
def folders(tmp_path: Path, photo_family: Family) -> tuple[Path, Path]:
    """Two folders of the made-up photos."""
    files = [
        one
        for one in sorted(photo_family.folder.rglob("*"))
        if one.suffix.lower() in (".jpg", ".heic") and one.stat().st_size > 1000
    ]
    for number, file in enumerate(files):
        place = tmp_path / ("one" if number % 3 else "two") / file.relative_to(photo_family.folder)
        place.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, place)
    return tmp_path / "one", tmp_path / "two"


def take(service: Service, folder: Path, ends: str = "done", **options: Any) -> dict[str, Any]:
    job = service.import_start("photos", str(folder), options)
    done = service.wait(job["id"], 120)
    assert done["status"] == ends, done["error"]
    return done


def undo_it(service: Service) -> dict[str, Any]:
    done = service.wait(service.import_undo()["id"], 120)
    assert done["status"] == "done", done["error"]
    return done


def seen(box: Path) -> dict[str, str]:
    """Every file a person can see in the box, with the photos' thumbnails and faces."""
    skip = (".caixa", ".qfoto")
    files = [
        *(f for f in box.rglob("*") if f.is_file() and not set(skip) & set(f.relative_to(box).parts)),
        *(f for name in ("thumbs", "faces") for f in (box / "Photos/.qfoto" / name).rglob("*") if f.is_file()),
    ]
    return {str(f.relative_to(box)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}


def stop_at(service: Service, stage: str, current: int) -> None:
    """Stop the next import when it is that far, as a person does."""

    def heard(name: str, payload: dict[str, Any]) -> None:
        if name == "job.progress" and payload["stage"] == stage and payload["current"] >= current:
            service.import_cancel(payload["job"])

    service.subscribe(heard)


def test_an_import_of_photos_is_undone(service: Service, folders: tuple[Path, Path], tmp_path: Path) -> None:
    box = tmp_path / "Box"
    take(service, folders[0])
    before = seen(box)
    source = {f: f.read_bytes() for f in folders[1].rglob("*") if f.is_file()}
    assert take(service, folders[1])["result"]["inserted"] > 5
    assert seen(box) != before
    info = service.import_undo_info()
    assert info["collector"] == "photos" and info["reason"] is None
    undo_it(service)
    assert seen(box) == before
    assert {f: f.read_bytes() for f in folders[1].rglob("*") if f.is_file()} == source


def test_the_first_import_undone_leaves_no_photos_folder(
    service: Service, folders: tuple[Path, Path], tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    readme = (box / "README.md").read_text("utf-8")
    take(service, folders[0])
    assert photos.there(service._require_box())
    undo_it(service)
    assert not (box / "Photos").exists()
    assert (box / "README.md").read_text("utf-8") == readme


def test_undoing_something_else_never_touches_the_photos(
    service: Service, folders: tuple[Path, Path], tmp_path: Path, fixture_family: Any
) -> None:
    box = tmp_path / "Box"
    chat = str(fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt")
    job = service.wait(service.import_start("whatsapp", chat)["id"], 120)
    assert job["status"] == "done", job["error"]
    (box / "Photos").mkdir()
    (box / "Photos" / "mine.jpg").write_bytes(b"put here by hand, since")
    undo_it(service)
    assert (box / "Photos" / "mine.jpg").read_bytes() == b"put here by hand, since"
    assert not (box / "People" / "Ana Costa").exists()


def test_a_stopped_import_is_undone_too(
    service: Service, folders: tuple[Path, Path], tmp_path: Path
) -> None:
    stop_at(service, "faces", 1)  # every photo is in by then
    take(service, folders[0], ends="cancelled")
    assert (tmp_path / "Box/Photos").is_dir()
    undo_it(service)
    assert not (tmp_path / "Box/Photos").exists()


@pytest.mark.parametrize("ends", ["done", "cancelled"])
def test_a_library_that_came_whole_is_undone(
    service: Service, folders: tuple[Path, Path], tmp_path: Path, ends: str
) -> None:
    from qfoto import commands

    library = tmp_path / "My photos"
    commands.take_in(library, folders[0], time_zone="UTC")
    (library / "notes.txt").write_text("a file that is no photo")
    if ends == "cancelled":
        stop_at(service, "importing", 1)
    take(service, library, ends=ends, workers=1)
    assert (tmp_path / "Box/Photos").is_dir()
    undo_it(service)
    assert not (tmp_path / "Box/Photos").exists() and (library / "notes.txt").is_file()


def test_an_import_that_moved_cannot_be_undone(
    service: Service, folders: tuple[Path, Path], tmp_path: Path
) -> None:
    done = take(service, folders[0], move=True)
    assert done["result"]["originals_removed"] > 5
    info = service.import_undo_info()
    assert info["job"] is None and "only copy" in info["reason"] and "PDF" not in info["reason"]
    assert info["blocked"] == done["id"]
    held = seen(tmp_path / "Box")
    with pytest.raises(ServiceError, match="only copy"):
        service.import_undo()
    assert seen(tmp_path / "Box") == held


def test_nor_can_one_that_was_stopped_while_it_moved(
    service: Service, folders: tuple[Path, Path]
) -> None:
    stop_at(service, "importing", 1)
    take(service, folders[0], ends="cancelled", move=True, workers=1)
    info = service.import_undo_info()
    assert info["job"] is None and "only copy" in info["reason"]


def test_a_move_that_removed_nothing_can_be_undone(
    service: Service, folders: tuple[Path, Path], tmp_path: Path
) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    take(service, empty, move=True)
    assert service.import_undo_info()["reason"] is None
