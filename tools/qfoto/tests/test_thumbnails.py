"""The two thumbnails: their size, that they are upright, and that they say nothing else."""

from __future__ import annotations

import shutil
from io import BytesIO
from pathlib import Path
from typing import Iterator

import pytest
from needed import needs
from photo_family import SIZE, STORED, Family, draw

from PIL import Image

from qfoto import index, intake, pictures, thumbnails, video
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool
from qfoto.library import Library


@pytest.fixture(scope="module")
def tool() -> Iterator[Exiftool]:
    with Exiftool() as one:
        yield one


def opened(data: bytes) -> Image.Image:
    image = Image.open(BytesIO(data))
    image.load()
    return image


def is_upright(image: Image.Image) -> bool:
    """The made-up pictures have a blue sky above."""
    sky = image.convert("RGB").getpixel((image.width // 2, 2))
    ground = image.convert("RGB").getpixel((image.width // 2, image.height - 3))
    assert isinstance(sky, tuple) and isinstance(ground, tuple)
    return bool(sky[2] > 120 and sky[2] > 1.5 * sky[0] and not ground[2] > 1.5 * ground[0])


PHOTOS = [
    ("Faces/face 1.jpg", "jpg"), ("Faces/face 6.jpg", "jpg"), ("Camera/IMG_0003.HEIC", "heic"),
    ("Faces/turned.tif", "tif"), ("Camera/IMG_0004.DNG", "raw"), ("Saved/picture.png", "png"),
    ("Saved/drawing.webp", "webp"), ("Saved/wave.gif", "gif"),
]  # fmt: skip


@pytest.mark.parametrize(("name", "content"), PHOTOS)
def test_every_kind_of_photo(family: Family, tool: Exiftool, name: str, content: str) -> None:
    drawn = thumbnails.draw(family[name], content, tool)
    assert drawn.size == SIZE
    for data, size in ((drawn.large, SIZE), (drawn.small, (400, 300))):
        image = opened(data)
        assert (image.format, image.mode, image.size) == ("JPEG", "RGB", size)
        assert is_upright(image)


def test_a_large_photo_held_on_its_side(tmp_path: Path, tool: Exiftool) -> None:
    stored = draw("portrait", (3024, 4032)).transpose(STORED[6])
    exif = Image.Exif()
    exif[0x0112] = 6
    stored.save(tmp_path / "x.jpg", exif=exif, quality=80, comment="secret", xmp=b"<x>secret</x>")
    drawn = thumbnails.draw(tmp_path / "x.jpg", "jpg", tool)
    assert drawn.size == (3024, 4032)
    assert opened(drawn.large).size == (810, 1080) and opened(drawn.small).size == (300, 400)
    assert is_upright(opened(drawn.large)) and is_upright(opened(drawn.small))


def test_nothing_else_is_in_them(family: Family, tool: Exiftool, tmp_path: Path) -> None:
    source = tmp_path / "x.jpg"
    with Image.open(family["Camera/IMG_0001.JPG"]) as image:
        said = {key: image.info[key] for key in ("exif", "xmp") if key in image.info}
        image.save(source, comment="secret", **said)
    drawn = thumbnails.draw(source, "jpg", tool)
    for data in drawn[:2]:
        (tmp_path / "t.jpg").write_bytes(data)
        said = tool.read([tmp_path / "t.jpg"])[0]
        assert {tag.split(":")[0] for tag in said} <= {"File", "Composite"}, said
        assert b"secret" not in data and opened(data).info["icc_profile"] == pictures.srgb()


def test_colours_are_turned_into_srgb(tmp_path: Path, tool: Exiftool) -> None:
    """With a made-up profile, whose red is green and whose green is red."""
    red, green = b"rXYZ", b"gXYZ"
    turned = pictures.srgb().replace(red, b"????").replace(green, red).replace(b"????", green)
    image = Image.new("RGB", (400, 300), (200, 100, 50))
    image.save(tmp_path / "x.png", icc_profile=turned)
    pixel = opened(thumbnails.draw(tmp_path / "x.png", "png", tool).large).getpixel((100, 100))
    assert isinstance(pixel, tuple)
    assert all(abs(a - b) < 12 for a, b in zip(pixel, (100, 200, 50))), pixel


@pytest.mark.parametrize("size", [(800, 600), (1, 1), (5000, 20)])
def test_none_is_made_larger(tmp_path: Path, tool: Exiftool, size: tuple[int, int]) -> None:
    Image.new("RGB", size, "red").save(tmp_path / "x.png")
    drawn = thumbnails.draw(tmp_path / "x.png", "png", tool)
    share = min(1, 1080 / max(size))
    expected = tuple(max(1, round(side * share)) for side in size)
    assert opened(drawn.large).size == expected and drawn.size == size


def test_a_photo_cut_short_shows_what_is_there(family: Family, tool: Exiftool) -> None:
    image = opened(thumbnails.draw(family["Broken/cut short.jpg"], "jpg", tool).large)
    assert image.size == SIZE
    pixel = image.getpixel((320, 2))
    assert isinstance(pixel, tuple) and pixel[2] > 1.5 * pixel[0]


def test_what_is_no_picture_says_so(tmp_path: Path, tool: Exiftool) -> None:
    (tmp_path / "x.jpg").write_bytes(b"\xff\xd8\xff" + b"\0" * 99)
    with pytest.raises(QfotoError, match="its picture cannot be read"):
        thumbnails.draw(tmp_path / "x.jpg", "jpg", tool)


@needs("ffmpeg")
@pytest.mark.parametrize(
    "name", ["Camera/VID_0008.MP4", "Camera/IMG_0007.MOV", "Camera/Old clip.avi"]
)
def test_a_video_s_still(family: Family, tool: Exiftool, name: str) -> None:
    drawn = thumbnails.draw(family[name], name[-3:].lower(), tool)
    assert opened(drawn.large).size == drawn.size == (320, 240)


@needs("ffmpeg")
def test_what_is_no_video_says_so(tmp_path: Path, tool: Exiftool) -> None:
    (tmp_path / "x.mp4").write_bytes(b"\0\0\0\x18ftypmp42" + b"\0" * 99)
    with pytest.raises(QfotoError, match="FFmpeg found no picture"):
        thumbnails.draw(tmp_path / "x.mp4", "mp4", tool)


def test_without_ffmpeg(family: Family, tool: Exiftool, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(video, "find", lambda: None)
    with pytest.raises(QfotoError, match="not installed"):
        thumbnails.draw(family["Camera/IMG_0007.JPG"], "mp4", tool)


def test_names() -> None:
    assert thumbnails.name_of("2023/7 - July/IMG_1.HEIC", 5) == (
        "2023/7 - July/IMG_1.HEIC.jpg",
        False,
    )
    assert thumbnails.name_of("x.jpg", 5) == ("x.jpg.jpg", False)
    for letter in ("a", "\u00e9", "\u5bb6"):
        name = letter * (251 // len(letter.encode())) + ".jpg"
        named, long = thumbnails.name_of(f"Undated/{name}", 1234)
        assert long and named.endswith("~1234.jpg") and named.startswith(f"Undated/{letter * 60}")
        assert len(named.split("/")[1].encode()) <= 255


# --- made again ---


@pytest.fixture
def library(tmp_path: Path, family: Family) -> Iterator[Library]:
    source = tmp_path / "in"
    source.mkdir()
    for name in ("Camera/IMG_0001.JPG", "Faces/face 6.jpg", "Saved/drawing.webp"):
        shutil.copy2(family[name], source)
    with Library.create(tmp_path / "library", time_zone="UTC") as opened:
        assert len(intake.take_in(opened, source).of("transferred")) == 3
        yield opened


def held(library: Library) -> dict[str, bytes]:
    files = (path for path in library.thumbnails.rglob("*") if path.is_file())
    return {str(path.relative_to(library.thumbnails)): path.read_bytes() for path in files}


def test_what_is_gone_is_made_again_and_nothing_else(library: Library) -> None:
    before = held(library)
    assert len(before) == 6 and thumbnails.refresh(library) == thumbnails.Report()
    next(library.thumbnails.glob("small/Undated/*")).unlink()
    report = thumbnails.refresh(library)
    assert report.made == 1 and held(library) == before
    shutil.rmtree(library.thumbnails)
    assert thumbnails.refresh(library).made == 3 and held(library) == before


def test_a_newer_specification_makes_them_all_again(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(thumbnails, "VERSION", thumbnails.VERSION + 1)
    monkeypatch.setattr(thumbnails, "SMALL", thumbnails.Size("small", 100, 40))
    assert thumbnails.refresh(library).made == 3 and thumbnails.refresh(library).made == 0
    [small] = library.thumbnails.glob("small/Undated/*")
    assert opened(small.read_bytes()).size == (100, 75)


def test_what_failed_waits_until_its_photo_changes(library: Library) -> None:
    photo = library.root / "Undated/drawing.webp"
    photo.write_bytes(b"RIFF\0\0\0\0WEBP")
    shutil.rmtree(library.thumbnails)
    report = thumbnails.refresh(library)
    assert report.made == 2 and [path for path, _ in report.failed] == ["Undated/drawing.webp"]
    assert thumbnails.refresh(library) == thumbnails.Report()


def test_it_can_be_stopped(library: Library) -> None:
    shutil.rmtree(library.thumbnails)
    told: list[tuple[int, int, str]] = []
    report = thumbnails.refresh(
        library, progress=lambda *said: told.append(said), cancelled=lambda: True
    )
    assert told[0][:2] == (3, 3) and not report.stopped  # (they were all in hand)


def test_strays_and_empty_folders_go(library: Library) -> None:
    before = held(library)
    stray = library.thumbnails / "large/2001/1 - January/x.jpg.jpg"
    stray.parent.mkdir(parents=True)
    stray.write_bytes(b"x")
    assert thumbnails.tidy(library) == 1 and held(library) == before
    assert not (library.thumbnails / "large/2001").exists()


def test_a_very_long_name(library: Library, tmp_path: Path, family: Family) -> None:
    photo = tmp_path / ("a" * 251 + ".jpg")
    shutil.copy2(family["Same name/1/x.jpg"], photo)
    [one] = intake.take_in(library, photo).of("transferred")
    assert one.destination == f"Undated/{photo.name}"
    [(photo_id, name)] = library.database.execute(
        "SELECT photo_id, thumbnail_path_override FROM cx_photo_status"
        " WHERE thumbnail_path_override IS NOT NULL"
    )
    assert name.endswith(f"~{photo_id}.jpg")
    assert all(path.is_file() for path in thumbnails.paths(library.folder, name))
    assert thumbnails.refresh(library).made == 0 and thumbnails.tidy(library) == 0
    index.write(library)
    text = (library.gallery / "data/photos-0.js").read_text("utf-8")
    assert f'"long":[3,"{name}"]' in text
