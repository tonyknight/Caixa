"""JPEGs that can stand alone, from HEIC, RAW and TIFF."""

from __future__ import annotations

import builtins
import shutil
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageCms
from photo_family import FACE, SIZE, SKIN, STORED, Family, _jpeg, dng, draw

from qfoto import convert, intake, regions
from qfoto.exiftool import Exiftool
from qfoto.kinds import Kind
from qfoto.library import Library

CONVERTED = {
    "Camera/IMG_0002.HEIC": 1, "Camera/IMG_0003.HEIC": 6, "Camera/IMG_0004.DNG": 1,
    "Camera/IMG_0005.DNG": 1, "Scans/scan.tif": 1, "Scans/page 2.tif": 1, "Faces/turned.tif": 6,
}  # fmt: skip


@pytest.fixture
def library(tmp_path: Path) -> Any:
    with Library.create(tmp_path / "library", time_zone="UTC") as opened:
        yield opened


def close(pixel: object, colour: tuple[int, ...], by: int = 40) -> bool:
    assert isinstance(pixel, tuple)
    return all(abs(a - b) < by for a, b in zip(pixel, colour))


def test_every_heic_raw_and_tiff_becomes_a_whole_upright_jpeg(
    library: Library, family: Family
) -> None:
    pytest.importorskip("rawpy")
    result = intake.take_in(library, family.folder, move=False)
    places = {str(o.source.relative_to(family.folder)): o for o in result.of("transferred")}
    converted = {name for name, one in places.items() if one.action == "convert"}
    assert converted == set(CONVERTED)
    with Exiftool() as tool:
        read = tool.read([library.root / places[name].destination for name in CONVERTED])
        sources = tool.read([family[name] for name in CONVERTED])
    for name, said, source in zip(CONVERTED, read, sources):
        file = library.root / places[name].destination
        assert file.suffix == ".jpg"
        with Image.open(file) as image:
            assert image.format == "JPEG" and image.size == SIZE, name
            if not name.endswith("5.DNG"):  # (a developed RAW has its own colours)
                assert close(image.getpixel((320, 10)), (20, 60, 200)), name
        assert said.get("IFD0:Orientation", "1") == "1" and "XMP-tiff:Orientation" not in said
        assert said["XMP-qmorig:OriginalSHA256"] == intake.hash_of(family[name])
        assert (said["ExifIFD:ExifImageWidth"], said["ExifIFD:ExifImageHeight"]) == ("640", "480")
        for tag, value in source.items():
            group = tag.split(":")[0]
            if (
                group in ("IPTC", "GPS")
                or group.startswith("XMP-")
                and group not in ("XMP-mwg-rs", "XMP-tiff")
            ):
                assert said.get(tag) == value, (name, tag)
        for tag in (
            "IFD0:Make",
            "IFD0:Model",
            "ExifIFD:DateTimeOriginal",
            "ExifIFD:SubSecTimeOriginal",
        ):
            assert said.get(tag) == source.get(tag), (name, tag)
    rows = dict(library.database.execute("SELECT original_sha256, converted_from FROM cx_photo"))
    for name in CONVERTED:
        assert rows[intake.hash_of(family[name])] == Path(name).suffix[1:].lower()
    assert sorted(result.originals_left) == sorted(family[name] for name in CONVERTED)
    assert not intake.take_in(library, family.folder).of("transferred")  # each is recognized


@pytest.mark.parametrize("name", ["Camera/IMG_0003.HEIC", "Faces/turned.tif"])
def test_a_marked_face_is_in_its_place_in_the_jpeg(
    library: Library, family: Family, name: str
) -> None:
    [one] = intake.take_in(library, family[name]).of("transferred")
    with Exiftool() as tool:
        [said] = tool.read([library.root / one.destination])
    [face], _ = regions.read_mwg(said["XMP-mwg-rs:RegionInfo"])
    centre = (face.left + face.width / 2, face.top + face.height / 2)
    assert centre == pytest.approx(FACE[:2], abs=0.002) and face.applied == SIZE
    with Image.open(library.root / one.destination) as image:
        assert close(image.getpixel((round(centre[0] * SIZE[0]), round(centre[1] * SIZE[1]))), SKIN)


def test_an_original_is_never_removed_even_in_a_move(
    library: Library, family: Family, tmp_path: Path
) -> None:
    source = tmp_path / "in"
    source.mkdir()
    for name in (
        "Camera/IMG_0002.HEIC",
        "Scans/scan.tif",
        "Camera/IMG_0004.DNG",
        "Same name/1/x.jpg",
    ):
        shutil.copy2(family[name], source)
    for _ in range(2):  # also not as a duplicate
        result = intake.take_in(library, source, move=True)
        assert {p.name for p in source.iterdir()} == {"IMG_0002.HEIC", "scan.tif", "IMG_0004.DNG"}
    assert len(result.of("skipped")) == 3


def raw(folder: Path, name: str, image: Image.Image, embedded: bool = True, turn: int = 1) -> Path:
    path = folder / name
    path.write_bytes(dng(image, embedded))
    if turn != 1:
        with Exiftool() as tool:
            tool.write(["-overwrite_original", f"-IFD0:Orientation#={turn}", str(path)])
    return path


def make(path: Path, target: Path, sidecars: list[Path] = []) -> Image.Image:
    with Exiftool() as tool:
        convert.to_jpeg(path, Kind("raw", "photo", True), "a" * 64, target, sidecars, tool)
    with Image.open(target) as image:
        image.load()
        return image


def test_a_raw_gives_the_very_jpeg_its_camera_put_inside(tmp_path: Path) -> None:
    picture = draw("a raw")
    image = make(raw(tmp_path, "a.dng", picture), tmp_path / "a.jpg")
    with Image.open(__import__("io").BytesIO(_jpeg(picture, 92))) as inside:
        assert image.tobytes() == inside.convert("RGB").tobytes()


def test_a_raw_held_on_its_side_comes_out_upright(tmp_path: Path) -> None:
    pytest.importorskip("rawpy")
    picture = draw("a raw").transpose(STORED[6])
    for embedded in (True, False):
        image = make(
            raw(tmp_path, f"{embedded}.dng", picture, embedded, turn=6),
            tmp_path / f"{embedded}.jpg",
        )
        assert image.size == SIZE
        top, bottom = image.getpixel((320, 10)), image.getpixel((320, 470))
        assert isinstance(top, tuple) and isinstance(bottom, tuple)
        assert top[2] > 1.5 * top[0] and not (bottom[2] > 1.5 * bottom[0] and close(bottom, top))


def test_a_raw_with_only_a_small_jpeg_inside_is_developed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("rawpy")
    path = raw(tmp_path, "a.dng", draw("a raw"))
    small = _jpeg(draw("a raw").resize((160, 120)))
    run = Exiftool.run
    monkeypatch.setattr(
        Exiftool, "run", lambda self, words: (small, "") if "-b" in words else run(self, words)
    )
    with Exiftool() as tool:
        assert convert.way(path, Kind("raw", "photo", True), tool) == "develop"


def test_without_rawpy_such_a_raw_is_left_and_said(
    library: Library, family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = builtins.__import__

    def without(name: str, *rest: Any) -> Any:
        if name == "rawpy":
            raise ImportError(name)
        return real(name, *rest)

    monkeypatch.setattr(builtins, "__import__", without)
    result = intake.take_in(library, family["Camera"])
    went = {o.source.name: o for o in result.outcomes}
    assert went["IMG_0004.DNG"].action == "convert"
    assert (
        went["IMG_0005.DNG"].outcome == "skipped"
        and "pip install rawpy" in went["IMG_0005.DNG"].reason
    )


def test_a_raw_s_sidecar_is_written_into_its_jpeg(
    library: Library, family: Family, tmp_path: Path
) -> None:
    source = tmp_path / "in"
    source.mkdir()
    raw(source, "a.dng", draw("a raw")).rename(source / "a.nef")
    shutil.copy2(family["Sidecars/DSC_0100.xmp"], source / "a.xmp")
    [one] = intake.take_in(library, source).of("transferred")
    held = library.root / one.destination
    with Exiftool() as tool:
        assert tool.read([held])[0]["XMP-dc:Description"] == "Written beside the photo"
    assert held.with_suffix(".xmp").is_file()


def test_the_photo_s_own_colours_are_kept(library: Library, tmp_path: Path) -> None:
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
    data = profile.tobytes() + b"\0" * 4  # one of its own, not to be mistaken for the usual
    draw("a scan").save(tmp_path / "scan.tif", icc_profile=data)
    [one] = intake.take_in(library, tmp_path / "scan.tif").of("transferred")
    with Image.open(library.root / one.destination) as image:
        assert image.info["icc_profile"] == data
        assert image.layer[0][1:3] == (1, 1)  # type: ignore[attr-defined]  # every pixel's own colour


def test_a_picture_that_cannot_be_read_fails_and_the_others_go_on(
    library: Library, family: Family, tmp_path: Path
) -> None:
    source = tmp_path / "in"
    source.mkdir()
    (source / "broken.tif").write_bytes(family["Scans/scan.tif"].read_bytes()[:600])
    shutil.copy2(family["Scans/page 2.tif"], source)
    result = intake.take_in(library, source)
    assert [(o.source.name, "cannot be read" in o.reason) for o in result.of("failed")] == [
        ("broken.tif", True)
    ]
    assert len(result.of("transferred")) == 1
