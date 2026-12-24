"""A JPEG that can stand alone, from what browsers cannot show: HEIC, camera RAW and TIFF (D10-D12).

Full size, upright, quality 95, with the photo's own colour profile, everything exiftool can carry
over, and the fingerprint of the file it was made from.
"""

from __future__ import annotations

import json
import os
import shutil
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image

from qfoto import pictures, regions
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool
from qfoto.kinds import Kind
from qfoto.metadata import sources
from qfoto.pictures import Picture

QUALITY = 95
FULL = 0.9  # of a RAW's size: its JPEG counts as full-size from here on, as cameras trim the edges
INSIDE = ("JpgFromRaw", "JpgFromRaw2", "PreviewImage", "OtherImage")  # JPEGs cameras put in a RAW
NO_WAY = "a RAW with no full-size JPEG inside; qfoto can develop it once rawpy is installed (pip install rawpy)"

# What describes how the source stored its picture, and would be wrong in the JPEG.
LEFT_OUT = [
    "--IFD1:all", "--ThumbnailImage", "--PreviewImage", "--JpgFromRaw", "--JpgFromRaw2", "--OtherImage",
    "--ICC_Profile:all", "--MPF:all", "--IFD0:Orientation", "--XMP-tiff:Orientation",
    "--XMP-tiff:ImageWidth", "--XMP-tiff:ImageHeight", "--XMP-tiff:Compression", "--XMP-tiff:BitsPerSample",
    "--XMP-tiff:PhotometricInterpretation", "--XMP-tiff:SamplesPerPixel", "--XMP-tiff:PlanarConfiguration",
]  # fmt: skip


def rawpy_is_here() -> bool:
    try:
        import rawpy  # noqa: F401
    except ImportError:
        return False
    return True


def way(path: Path, kind: Kind, tool: Exiftool) -> str | None:
    """How a file would be converted: `decode`, `inside` (a RAW's own JPEG) or `develop`; None when
    it cannot be."""
    if kind.content != "raw":
        return "decode"
    if _inside(path, tool) is not None:
        return "inside"
    return "develop" if rawpy_is_here() else None


def type_of(path: Path, content: str) -> str:
    """What a file is called by what it is: `heic`, `cr2`."""
    return path.suffix.lower().lstrip(".") or content


def to_jpeg(
    path: Path, kind: Kind, sha256: str, target: Path, sidecars: list[Path], tool: Exiftool
) -> None:
    """Make `target` from the photo at `path`. `sidecars` are our own copies, turned to match."""
    said = tool.read([path])[0]
    turn = int(said.get("IFD0:Orientation") or 1)
    data: bytes | None = None
    inside = _inside(path, tool) if kind.content == "raw" else None
    if inside is not None:
        data, image, profile = _upright(inside, turn, _size_of(path, tool))
    else:
        image, profile, _ = picture(path, kind.content, tool)
    size = image.size
    if data is None:
        keep = {"icc_profile": profile} if profile else {}
        with target.open("xb") as file:
            image.save(file, "JPEG", quality=QUALITY, subsampling=0, optimize=True, **keep)
    else:
        target.write_bytes(data)
    _carry(path, target, size, sha256, turn, said, tool)
    if path.suffix.lower().lstrip(".") not in sources()["writable"]:
        for sidecar in reversed(sidecars):  # what editing programs write for a RAW is its metadata
            tool.write(["-m", "-overwrite_original", "-tagsFromFile", str(sidecar), "-XMP:all", *LEFT_OUT, str(target)])  # fmt: skip
    made = history(type_of(path, kind.content))  # added to what the sidecar may have said
    tool.write(["-m", "-overwrite_original", f"-XMP-xmpMM:History+={made}", str(target)])
    stored = (size[1], size[0]) if turn >= 5 else size
    for sidecar in sidecars:
        _turn_regions(sidecar, tool.read([sidecar])[0], turn, stored, tool)
    shutil.copystat(path, target)
    os.chmod(target, 0o644)


def picture(path: Path, content: str, tool: Exiftool, least: int | None = None) -> Picture:
    """Any photo's picture, upright. With `least`, for a thumbnail: it may be read smaller, and a RAW
    may give any JPEG it has inside."""
    try:
        if content != "raw":
            return pictures.open_upright(path, least)
        inside = _inside(path, tool, share=0.0 if least else FULL)
        if inside is None:
            image, profile = _develop(path)
            return Picture(image, profile, image.size)
        said = tool.read([path])[0]
        turn, stored = int(said.get("IFD0:Orientation") or 1), _size_of(path, tool)
        _, image, profile = _upright(inside, turn, stored)
        return Picture(image, profile, stored[::-1] if turn >= 5 else stored)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise QfotoError(f"its picture cannot be read: {error}") from error


def history(made_from: str) -> str:
    """What the JPEG's own history says of this, in the form XMP has for it."""
    return f"{{Action=converted,Parameters=from {made_from} to jpg,SoftwareAgent=qfoto}}"


def _carry(
    path: Path,
    target: Path,
    size: tuple[int, int],
    sha256: str,
    turn: int,
    said: dict[str, Any],
    tool: Exiftool,
) -> None:
    """Everything the source says, into the JPEG."""
    tool.write([
        "-m", "-overwrite_original", "-tagsFromFile", str(path), "-all:all", *LEFT_OUT,
        "-IFD0:Orientation#=1", f"-ExifIFD:ExifImageWidth={size[0]}", f"-ExifIFD:ExifImageHeight={size[1]}",
        f"-XMP-qmorig:OriginalSHA256={sha256}", str(target),
    ])  # fmt: skip
    _turn_regions(target, said, turn, (size[1], size[0]) if turn >= 5 else size, tool)


def _turn_regions(
    file: Path, said: dict[str, Any], turn: int, stored: tuple[int, int], tool: Exiftool
) -> None:
    """Turn the rectangles a file marks, now that its picture is upright."""
    if turn not in range(2, 9):
        return
    new: dict[str, Any] = {}
    for tag, turned in (
        ("XMP-mwg-rs:RegionInfo", regions.turned_mwg),
        ("XMP-MP:RegionInfoMP", regions.turned_microsoft),
    ):
        if tag in said:
            new[tag] = turned(said[tag], turn, stored)
    if new:
        write_tags(file, new, tool)


def write_tags(file: Path, tags: dict[str, Any], tool: Exiftool) -> None:
    """Write tags that are more than plain text, such as structures and lists."""
    listed = file.with_name(file.name + ".json")
    listed.write_text(json.dumps([{"SourceFile": "*", **tags}]), "utf-8")
    try:
        tool.write(["-m", "-n", "-struct", "-overwrite_original", f"-json={listed}", str(file)])
    finally:
        listed.unlink()


def _size_of(path: Path, tool: Exiftool) -> tuple[int, int]:
    """How a RAW file's picture is stored: the largest size its parts give."""
    pairs = (("ImageWidth", "ImageHeight"), ("ExifImageWidth", "ExifImageHeight"))
    answer, _ = tool.run(
        ["-j", "-n", "-a", "-G1", *(f"-{n}" for pair in pairs for n in pair), str(path)]
    )
    said = json.loads(answer or b"[{}]")[0]
    sizes = [(0, 0)]
    for tag in said:
        for wide, high in pairs:
            if tag.endswith(f":{wide}"):
                other = tag[: -len(wide)] + high
                if isinstance(said[tag], int) and isinstance(said.get(other), int):
                    sizes.append((said[tag], said[other]))
    return max(sizes, key=lambda size: size[0] * size[1])


def _inside(path: Path, tool: Exiftool, share: float = FULL) -> bytes | None:
    """The JPEG a camera put in its RAW file; None when none is that share of the full size."""
    full = max(_size_of(path, tool))
    best: tuple[int, bytes] | None = None
    for tag in INSIDE:
        data, _ = tool.run(["-b", f"-{tag}", str(path)])
        try:
            with Image.open(BytesIO(data)) as image:
                longest = max(image.size) if image.format == "JPEG" else 0
        except (OSError, ValueError):
            continue
        if longest and longest >= share * full and (best is None or longest > best[0]):
            best = (longest, data)
    return best[1] if best else None


def _upright(
    data: bytes, turn: int, stored: tuple[int, int]
) -> tuple[bytes | None, Image.Image, bytes | None]:
    """A RAW's own JPEG, upright: the very same bytes when it is so already."""
    with Image.open(BytesIO(data)) as image:
        own = image.getexif().get(0x0112)
        if turn >= 5 and (image.width < image.height) != (stored[0] < stored[1]):
            own = own or 1  # the camera turned it itself
        if (own or turn) == 1:
            image.load()
            return data, image.copy(), image.info.get("icc_profile")
        if own is None:
            image.load()
            turned = image.transpose(TURNS[turn]) if turn in TURNS else image.copy()
            return None, turned.convert("RGB"), image.info.get("icc_profile")
    turned, profile, _ = pictures.open_upright(BytesIO(data))
    return None, turned, profile


TURNS = {
    2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180, 4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE, 6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
}  # fmt: skip


def _develop(path: Path) -> tuple[Image.Image, bytes | None]:
    """Develop a RAW with rawpy (LibRaw), which turns it upright."""
    try:
        import rawpy
    except ImportError as error:
        raise QfotoError(NO_WAY) from error
    try:
        with rawpy.imread(str(path)) as raw:
            pixels = raw.postprocess(use_camera_wb=True, output_bps=8)
    except rawpy.LibRawError as error:
        raise QfotoError(f"rawpy cannot develop it: {error}") from error
    return Image.fromarray(pixels), pictures.srgb()
