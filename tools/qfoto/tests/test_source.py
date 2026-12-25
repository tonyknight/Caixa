"""What is in a folder of photos."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from photo_family import Family

from qfoto import config, source
from qfoto.errors import QfotoError
from qfoto.kinds import content_of

SETTINGS = config.new(time_zone="UTC")
WHY = {
    "hidden": {source.HIDDEN, source.PACKAGE},
    "unsupported": {source.UNSUPPORTED, source.OTHER_KIND},
    "raw with its jpeg": {source.PAIRED},
}


def test_the_family_is_told_apart(family: Family) -> None:
    found = source.look(family.folder, SETTINGS)
    photos = {str(p.path.relative_to(found.folder)): p for p in found.photos}
    left = {str(path.relative_to(found.folder)): why for path, why in found.left}
    assert not found.failed
    for entry in family.photos:
        name = entry["file"]
        if name in family.without:
            continue
        if entry["becomes"] or entry["why"] == "duplicate":
            video = Path(name).suffix.lower() in (".mov", ".mp4", ".avi")
            assert photos[name].kind.media == ("video" if video else "photo")
            convert = Path(name).suffix.lower() in (".heic", ".dng", ".tif")
            assert photos[name].kind.convert == convert, name
        else:
            why = left.get(name) or left[name.split("/")[0]]
            assert why in WHY[entry["why"]], name
    assert content_of(family["Saved/really a png.jpg"]) == "png"
    beside = {name: [s.name for s in p.sidecars] for name, p in photos.items() if p.sidecars}
    assert beside == {
        "Sidecars/DSC_0100.JPG": ["DSC_0100.xmp"],
        "Sidecars/DSC_0101.JPG": ["DSC_0101.JPG.xmp"],
    }


def test_photos_come_in_the_order_a_person_would_list_them(family: Family, tmp_path: Path) -> None:
    photo = family["Same name/1/x.jpg"].read_bytes()
    for name in ("x 10.jpg", "x 2.jpg", "X 1.jpg", "b/a.jpg", "a 10/a.jpg", "a 9/a.jpg"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(photo)
    names = [str(p.path.relative_to(tmp_path)) for p in source.look(tmp_path, SETTINGS).photos]
    assert names == ["X 1.jpg", "x 2.jpg", "x 10.jpg", "a 9/a.jpg", "a 10/a.jpg", "b/a.jpg"]


def test_both_sidecars_of_a_photo_the_longer_name_first(family: Family, tmp_path: Path) -> None:
    (tmp_path / "a.jpg").write_bytes(family["Same name/1/x.jpg"].read_bytes())
    for name in ("a.xmp", "A.JPG.XMP", "alone.xmp"):
        (tmp_path / name).write_text("x")
    found = source.look(tmp_path, SETTINGS)
    assert [s.name for s in found.photos[0].sidecars] == ["A.JPG.XMP", "a.xmp"]
    assert found.left == [(tmp_path / "alone.xmp", source.ALONE)]
    assert [p.sidecars for p in source.look(tmp_path / "a.jpg", SETTINGS).photos] == [
        found.photos[0].sidecars
    ]


def test_only_the_types_the_library_takes(family: Family) -> None:
    fewer = config.new(time_zone="UTC", photo_types=["jpg"], convert_types=[], video_types=[])
    kinds = {p.kind.content for p in source.look(family.folder, fewer).photos}
    assert kinds == {"jpg", "png"}  # (the PNG is the one called .jpg)


def test_the_library_is_not_its_own_source(family: Family, tmp_path: Path) -> None:
    library = tmp_path / "library"
    (library / "2023").mkdir(parents=True)
    (library / "2023/x.jpg").write_bytes(family["Same name/1/x.jpg"].read_bytes())
    (tmp_path / "y.jpg").write_bytes(family["Same name/1/x.jpg"].read_bytes())
    for place in (library, library / "2023"):
        with pytest.raises(QfotoError, match="qfoto scan"):
            source.look(place, SETTINGS, library)
    assert [p.path.name for p in source.look(tmp_path, SETTINGS, library).photos] == ["y.jpg"]
    with pytest.raises(QfotoError, match="There is no"):
        source.look(tmp_path / "nowhere", SETTINGS)


@pytest.mark.skipif(os.name == "nt", reason="Windows guards folders another way")
def test_a_folder_that_cannot_be_opened_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "closed").mkdir()
    scan = os.scandir

    def refusing(path: str) -> object:
        if str(path).endswith("closed"):
            raise PermissionError(13, "Permission denied", str(path))
        return scan(path)

    monkeypatch.setattr(os, "scandir", refusing)
    assert source.look(tmp_path, SETTINGS).failed == [(tmp_path / "closed", "Permission denied")]


@pytest.fixture
def mixed(family: Family, tmp_path: Path) -> Path:
    """A folder as people have them: three photos among many other things."""
    folder, photo = tmp_path / "mixed", family["Same name/1/x.jpg"].read_bytes()
    (folder / "Old.photoslibrary").mkdir(parents=True)
    (folder / "Program.app").mkdir()
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        (folder / name).write_bytes(photo)
    (folder / "a.CR2").write_bytes(b"II*\0" + bytes(100))
    for name in (
        ".DS_Store",
        "._a.jpg",
        "Thumbs.db",
        "notes.txt",
        "a.aae",
        "alone.xmp",
        "list.pdf",
    ):
        (folder / name).write_bytes(b"not a photo")
    for name in ("drawing.psd", "old.bmp", "film.mkv", "empty.jpg"):
        (folder / name).write_bytes(b"")
    return folder


def test_only_what_concerns_photos_is_told(mixed: Path) -> None:
    found = source.look(mixed, SETTINGS)
    told = {path.name: why for path, why in found.left if why not in source.QUIET}
    assert told == {
        "a.CR2": source.PAIRED,
        "Old.photoslibrary": source.PACKAGE,
        "drawing.psd": source.OTHER_KIND,
        "old.bmp": source.OTHER_KIND,
        "film.mkv": source.OTHER_KIND,
        "empty.jpg": source.OTHER_KIND,
    }
    assert len(found.left) == 14 and len(found.photos) == 3  # (the log has them all)
