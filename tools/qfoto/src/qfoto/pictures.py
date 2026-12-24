"""Opening any photo, upright and in ordinary colours."""

from __future__ import annotations

import struct
from functools import cache
from io import BytesIO
from pathlib import Path
from typing import NamedTuple

from PIL import Image, ImageCms, ImageOps

Image.MAX_IMAGE_PIXELS = 1_000_000_000  # scans can be very large; these are the owner's own files


@cache
def _with_heic() -> None:
    import pi_heif

    pi_heif.register_heif_opener()


@cache
def srgb() -> bytes:
    """The sRGB colour profile. It says when it was made: always the same, so that the same photo
    always gives the same thumbnail."""
    made = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    return made[:24] + struct.pack(">6H", 2000, 1, 1, 0, 0, 0) + made[36:]


END = b"\xff\xd9"  # of a JPEG


class Picture(NamedTuple):
    """A picture as it should be seen: upright, in eight-bit RGB."""

    image: Image.Image
    profile: bytes | None  # of its colours
    size: tuple[int, int]  # of the whole photo, which `image` may be smaller than


def open_upright(path: Path | BytesIO, least: int | None = None) -> Picture:
    """A photo's first picture. What can be seen through is laid on white. With `least`, a JPEG may
    be read smaller, which is much quicker, but not with a longest side below that many pixels."""
    _with_heic()
    with Image.open(path) as image:
        image.seek(0)
        size = image.size
        if least and image.format in ("JPEG", "MPO") and max(size) > least:
            share = least / max(size)
            image.draft(None, (int(size[0] * share), int(size[1] * share)))
        try:
            image.load()
        except OSError:
            if not least or image.format != "JPEG" or not isinstance(path, Path):
                raise
            whole = BytesIO(path.read_bytes() + END)  # cut short: a thumbnail shows what there is
            return open_upright(whole, least)
        profile = image.info.get("icc_profile") or None
        turned = ImageOps.exif_transpose(image)
        if turned.size == image.size[::-1]:
            size = size[::-1]
    return Picture(*plain(turned, profile), size)


def plain(image: Image.Image, profile: bytes | None) -> tuple[Image.Image, bytes | None]:
    """The same picture in eight-bit RGB, with the profile that is right for it then."""
    if image.mode in ("CMYK", "LAB", "YCbCr"):
        image, profile = _to_srgb(image, profile)
    elif image.mode.startswith("I;16") or image.mode == "I":
        image = image.point(lambda value: value / 256).convert("L")  # 16-bit grey
    if image.mode in ("LA", "PA", "RGBA", "RGBa") or "transparency" in image.info:
        image = image.convert("RGBA")
        white = Image.new("RGBA", image.size, "white")
        image = Image.alpha_composite(white, image)
    if image.mode != "RGB":
        grey = image.mode in ("L", "1", "F")
        image = image.convert("RGB")
        if grey:
            profile = None  # a grey profile does not fit colours
    image.info = {}  # (Pillow would write some of it into what is saved from this)
    return image, profile


def in_srgb(image: Image.Image, profile: bytes | None) -> Image.Image:
    """An RGB picture in sRGB, whatever profile it had."""
    if profile is None or profile == srgb():
        return image
    try:
        return ImageCms.profileToProfile(
            image, ImageCms.ImageCmsProfile(BytesIO(profile)), ImageCms.createProfile("sRGB"),
            renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
        ) or image  # fmt: skip
    except (OSError, ImageCms.PyCMSError):
        return image  # a broken profile: the colours as they are


def _to_srgb(image: Image.Image, profile: bytes | None) -> tuple[Image.Image, bytes | None]:
    if profile is not None:
        try:
            done = ImageCms.profileToProfile(
                image, ImageCms.ImageCmsProfile(BytesIO(profile)), ImageCms.createProfile("sRGB"),
                outputMode="RGB",
            )  # fmt: skip
            if done is not None:
                return done, None
        except (OSError, ImageCms.PyCMSError):
            pass
    if image.mode == "LAB":
        lab = ImageCms.createProfile("LAB")
        done = ImageCms.profileToProfile(
            image, lab, ImageCms.createProfile("sRGB"), outputMode="RGB"
        )
        if done is not None:
            return done, None
    return image.convert("RGB"), None
