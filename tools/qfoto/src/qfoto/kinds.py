"""What a file is, by its content: names are often wrong."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from qfoto.config import Config

# Camera RAW files are mostly TIFF inside, so for those the name says which.
RAW = {"dng", "cr2", "cr3", "nef", "nrw", "arw", "srf", "sr2", "raf", "orf", "rw2", "pef", "srw", "3fr", "iiq", "erf", "kdc", "dcr", "mos", "mef", "rwl", "x3f"}  # fmt: skip
HEIC_BRANDS = {b"heic", b"heix", b"hevc", b"heim", b"heis", b"hevm", b"mif1", b"msf1"}


@dataclass(frozen=True)
class Kind:
    """What a file is, and what happens to it when it is taken in."""

    content: str  # jpg, png, gif, webp, avif, heic, tif, raw, mov, mp4, avi
    media: str  # photo or video
    convert: bool  # comes in as a JPEG


def content_of(path: Path) -> str | None:
    """What the first bytes of a file say it is; None when it is no photo or video."""
    with path.open("rb") as file:
        start = file.read(64)
    extension = path.suffix.lower().lstrip(".")
    if start.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if start.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if start[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if start[:4] == b"RIFF":
        return {b"WEBP": "webp", b"AVI ": "avi"}.get(start[8:12])
    if start[4:8] == b"ftyp":
        brands = {start[8:12]} | {start[at : at + 4] for at in range(16, 64, 4)}
        if start[8:12] == b"crx ":
            return "raw"
        if brands & {b"avif", b"avis"}:
            return "avif"
        if start[8:12] in HEIC_BRANDS:
            return "heic"
        return "mov" if start[8:12] == b"qt  " else "mp4"
    if start[4:8] in (b"moov", b"mdat", b"wide", b"free", b"skip", b"pnot"):
        return "mov"  # (from before QuickTime said what it was)
    if start[:4] in (b"II*\0", b"MM\0*"):
        return "raw" if extension in RAW else "tif"
    raw = (b"FUJIFILMCCD-RAW", b"IIRO", b"IIRS", b"MMOR", b"IIU\0", b"FOVb")
    return "raw" if start.startswith(raw) else None


def kind_of(path: Path, config: Config) -> Kind | None:
    """What a file is; None when the library does not take it in."""
    content = content_of(path)
    if content is None:
        return None
    called = {path.suffix.lower().lstrip("."), content}
    if content in ("mov", "mp4", "avi"):
        return Kind(content, "video", False) if called & set(config.video_types) else None
    if content in ("heic", "tif", "raw"):
        if content == "raw" and called & RAW:
            called &= RAW
        return Kind(content, "photo", True) if called & set(config.convert_types) else None
    return Kind(content, "photo", False) if called & set(config.photo_types) else None
