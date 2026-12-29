"""The Photos importer: a folder of photos into `Photos/`, through qfoto (Phase1-QfotoIntegration, D4, D7, R1–R3)."""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

import pytest
from photo_family import Family

from caixa import dashboard, photos, requirements
from caixa.box import Box
from caixa.collectors.base import Cancelled, Collector, Progress
from caixa.collectors.inputs import InputError
from caixa.collectors.photos import Photos


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Our Family")


@pytest.fixture
def folder(photo_family: Family, tmp_path: Path) -> Path:
    """A few of the made-up photos, to be changed at will."""
    folder = tmp_path / "from the camera"
    folder.mkdir()
    for file in sorted(photo_family.folder.rglob("*")):
        if file.is_file() and file.suffix.lower() in (".jpg", ".png", ".heic", ".xmp"):
            place = folder / file.relative_to(photo_family.folder)
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file, place)
    (folder / "notes.txt").write_text("not a photo")
    return folder


def files(folder: Path) -> dict[str, bytes]:
    return {str(f.relative_to(folder)): f.read_bytes() for f in folder.rglob("*") if f.is_file()}


def test_it_is_an_importer_like_the_others() -> None:
    importer = Photos()
    assert isinstance(importer, Collector) and importer.info.id == "photos"
    assert importer.info.name == "Photos" and importer.info.inputs == ("folder",)
    move = importer.info.options_schema["properties"]["move"]
    assert move["default"] is False and "cannot be undone" in move["description"]


def test_a_preview_writes_nothing_and_says_what_would_come_in(box: Box, folder: Path) -> None:
    before, source = files(box.root), files(folder)
    told: list[Progress] = []
    said = Photos().preview(folder, {}, box, progress=told.append)
    assert files(box.root) == before and files(folder) == source
    assert said.items > 20 and said.first and said.last and said.first < said.last
    notes = "\n".join(said.warnings)
    assert "without a date" in notes and "Undated" in notes
    assert "HEIC" in notes and "stay where they are" in notes
    assert "notes.txt" not in notes  # what is no photo is nobody's concern
    assert told and told[-1].current == told[-1].total


def test_the_clip_of_a_live_photo_is_not_counted(
    box: Box, photo_family: Family, tmp_path: Path
) -> None:
    folder = tmp_path / "from the phone"
    folder.mkdir()
    for name in ("IMG_0007.JPG", "IMG_0007.MOV", "VID_0008.MP4"):
        shutil.copy2(photo_family[f"Camera/{name}"], folder)
    said = Photos().preview(folder, {}, box)
    assert said.items == 2 and any(note.startswith("1 clip of a Live Photo comes in") for note in said.warnings)
    result = Photos().run(box, folder, {}, lambda step: None)
    assert result.inserted == 2 and "1 clip of a Live Photo came in with its photo." in result.warnings
    from qfoto import commands

    held = commands.about(photos.root(box))
    assert (held.photos, held.videos, held.clips) == (1, 0, 1)  # (the video is in the home videos)
    assert result.videos == 1
    added = [(one["name"], one["added"]) for one in dashboard.recent(box)]
    assert added == [("Video", "1 added"), ("Photos", "1 added")]
    assert Photos().run(box, folder, {}, lambda step: None).inserted == 0


def test_photos_are_copied_by_date_and_only_once(box: Box, folder: Path) -> None:
    source = files(folder)
    expected = Photos().preview(folder, {}, box).items
    result = Photos().run(box, folder, {}, lambda step: None)
    assert files(folder) == source  # the originals are as they were
    assert result.inserted == expected and result.originals_removed == 0
    assert photos.there(box) and (box.root / "Photos" / "index.html").is_file()
    assert list((box.root / "Photos" / "2023").rglob("(2023-07-04) *.jpg"))
    assert "`Photos/`" in (box.root / "README.md").read_text(encoding="utf-8")
    assert dashboard.recent(box)[0]["name"] == "Photos"
    assert dashboard.recent(box)[0]["added"] == f"{expected:,} added"
    again = Photos().preview(folder, {}, box)
    assert again.items == 0 and any("in the box already" in note for note in again.warnings)
    result = Photos().run(box, folder, {}, lambda step: None)
    assert result.inserted == 0 and result.unchanged >= expected


def test_moving_removes_an_original_only_when_its_copy_is_there(box: Box, folder: Path) -> None:
    heic = [f for f in folder.rglob("*") if f.suffix.lower() == ".heic"]
    were = {f: f.read_bytes() for f in folder.rglob("*.jpg")}
    result = Photos().run(box, folder, {"move": True}, lambda step: None)
    assert heic and all(f.is_file() for f in heic)  # converted: the originals stay
    gone = [f for f in were if not f.exists()]
    assert len(gone) > 20 and result.originals_removed >= len(gone)
    held = {f.read_bytes() for f in (box.root / "Photos").rglob("*.jpg")}
    assert {were[f] for f in gone} <= held
    assert all(f.exists() for f, said in were.items() if said not in held)


def test_a_stopped_import_goes_on_from_there(
    box: Box, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from qfoto.parallel import Workers

    real = Workers.do

    def slowly(self: Workers, work: Any, *given: Any) -> Any:
        time.sleep(0.05)
        return real(self, work, *given)

    monkeypatch.setattr(Workers, "do", slowly)
    expected = Photos().preview(folder, {}, box).items

    def stop(step: Progress) -> None:
        if step.current:
            raise Cancelled()

    with pytest.raises(Cancelled):
        Photos().run(box, folder, {"workers": 1}, stop)
    part = Photos().preview(folder, {}, box).items
    assert 0 < part < expected
    result = Photos().run(box, folder, {}, lambda step: None)
    assert result.inserted == part


def test_the_box_s_workers_setting_is_used(
    box: Box, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from qfoto import commands

    from caixa import settings

    asked: list[Any] = []
    real = commands.take_in
    monkeypatch.setattr(
        commands, "take_in", lambda *a, **k: asked.append(k["workers"]) or real(*a, **k)
    )
    settings.save(box, {"workers": 2})
    Photos().preview(folder, {}, box)
    Photos().preview(folder, {"workers": 3}, box)
    assert asked == [2, 3]


def test_the_maps_follow_and_need_no_network_to_succeed(
    box: Box, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = Photos().run(box, folder, {}, lambda step: None)  # (no map can be had in the tests)
    assert any("street maps" in note for note in result.warnings)
    from qfoto import commands

    monkeypatch.setattr(commands, "maps", lambda *a, **k: pytest.fail("they are not wanted"))
    settings = box.root / "Photos" / ".qfoto" / "library.yaml"
    settings.write_text(settings.read_text("utf-8").replace("street_maps: true", "street_maps: false"), "utf-8")
    shutil.copy2(next(folder.rglob("*.jpg")), folder / "again.jpg")
    assert not any("maps" in n for n in Photos().run(box, folder, {}, lambda step: None).warnings)


@pytest.mark.parametrize("missing", ["exiftool", "qfoto"])
def test_what_is_missing_is_said_before_anything_begins(
    box: Box, folder: Path, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    if missing == "exiftool":
        monkeypatch.setenv("PATH", "")
    else:
        monkeypatch.setattr(requirements, "_found", lambda module: module != "qfoto")
    for start in (
        lambda: Photos().preview(folder, {}, box),
        lambda: Photos().run(box, folder, {}, lambda step: None),
    ):
        with pytest.raises(InputError) as said:
            start()
        assert missing in str(said.value).lower() and "nstall" in str(said.value)
    assert not (box.root / "Photos").exists()


def test_a_folder_that_is_not_there_or_has_no_photos(box: Box, tmp_path: Path) -> None:
    with pytest.raises(InputError):
        Photos().preview(tmp_path / "nowhere", {}, box)
    (tmp_path / "empty").mkdir()
    assert Photos().preview(tmp_path / "empty", {}, box).items == 0
