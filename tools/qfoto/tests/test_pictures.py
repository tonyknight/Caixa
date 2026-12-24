"""Opening photos: upright, eight-bit, in ordinary colours."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageCms
from photo_family import SIZE, Family

from qfoto import pictures


def is_blue(pixel: object) -> bool:
    assert isinstance(pixel, tuple)
    return bool(pixel[2] > 150 and pixel[0] < 90)


@pytest.mark.parametrize(
    "name",
    [f"Faces/face {n}.jpg" for n in range(1, 9)] + ["Faces/turned.tif", "Camera/IMG_0003.HEIC"],
)
def test_every_photo_opens_upright(family: Family, name: str) -> None:
    image = pictures.open_upright(family[name]).image
    assert image.size == SIZE and image.mode == "RGB"
    assert is_blue(image.getpixel((320, 10))) and not is_blue(image.getpixel((320, 470)))


def test_what_can_be_seen_through_is_on_white(family: Family) -> None:
    image = pictures.open_upright(family["Saved/see-through.png"]).image
    pixel = image.getpixel((320, 2))
    assert isinstance(pixel, tuple) and min(pixel) > 245


@pytest.mark.parametrize("mode", ["1", "L", "LA", "P", "RGBA", "CMYK", "I;16", "YCbCr", "LAB"])
def test_every_way_of_storing_colours(mode: str, tmp_path: Path) -> None:
    source = Image.new("RGB", (20, 10), (200, 200, 200))
    if mode == "I;16":
        image = Image.new("I;16", (20, 10), 200 * 256)
    elif mode == "LAB":
        image = ImageCms.profileToProfile(source, ImageCms.createProfile("sRGB"), ImageCms.createProfile("LAB"), outputMode="LAB")  # type: ignore[assignment]  # fmt: skip
    else:
        image = source.convert(mode)
    image.save(tmp_path / "x.tif")
    opened, profile, _ = pictures.open_upright(tmp_path / "x.tif")
    pixel = opened.getpixel((5, 5))
    assert opened.mode == "RGB" and isinstance(pixel, tuple)
    if mode != "1":
        assert all(abs(part - 200) < 6 for part in pixel), pixel


def test_a_profile_is_kept_and_can_be_left_for_srgb() -> None:
    out = BytesIO()
    Image.new("RGB", (8, 8), (10, 200, 30)).save(out, "JPEG", icc_profile=pictures.srgb())
    image, profile, _ = pictures.open_upright(BytesIO(out.getvalue()))
    assert profile == pictures.srgb()
    assert pictures.in_srgb(image, profile) is image
    assert pictures.in_srgb(image, b"broken") is image
