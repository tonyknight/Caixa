"""What is in a folder of photos: what can be taken in, and what is left and why."""

from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from qfoto.config import CONVERT_TYPES, PHOTO_TYPES, VIDEO_TYPES, Config
from qfoto.errors import QfotoError
from qfoto.kinds import RAW, Kind, content_of, kind_of

# Folders that macOS shows as one file. What is inside belongs to the program that made them.
PACKAGES = {".photoslibrary", ".photolibrary", ".aplibrary", ".migratedphotolibrary", ".lrdata", ".lrlibrary", ".app", ".imovielibrary", ".fcpbundle", ".cocatalog"}  # fmt: skip

PHOTO_PACKAGES = {".photoslibrary", ".photolibrary", ".aplibrary", ".migratedphotolibrary"}

# Why something is left where it is.
PACKAGE = "another program's photo library"
PAIRED = "a RAW whose JPEG is taken in"
OTHER_KIND = "a photo or video qfoto cannot take in"
# What is no photo is nobody's concern: only the log says these.
HIDDEN = "hidden"
OTHER_PACKAGE = "inside another program's files"
ALONE = "a sidecar with no photo"
UNSUPPORTED = "not a photo or video"
QUIET = {HIDDEN, OTHER_PACKAGE, ALONE, UNSUPPORTED}

# Names of photos and videos, those qfoto cannot read too.
PICTURES = RAW | set(PHOTO_TYPES + CONVERT_TYPES + VIDEO_TYPES) | {
    "avif", "bmp", "jfif", "jp2", "jpe", "jxl", "pcd", "psb", "psd", "tga",
    "3gp", "dv", "flv", "m2ts", "mkv", "mpeg", "mpg", "mts", "vob", "webm", "wmv",
}  # fmt: skip


@dataclass(frozen=True)
class Photo:
    """A file to take in, and the sidecars beside it."""

    path: Path
    kind: Kind
    sidecars: tuple[Path, ...] = ()


@dataclass
class Found:
    """What a folder holds."""

    folder: Path
    photos: list[Photo] = field(default_factory=list)
    left: list[tuple[Path, str]] = field(default_factory=list)  # and why
    failed: list[tuple[Path, str]] = field(default_factory=list)


def look(source: Path, config: Config, library: Path | None = None) -> Found:
    """Look all the way down a folder, or at one file. Nothing is opened for writing."""
    source = source.expanduser().resolve()
    if not source.exists():
        raise QfotoError(f"There is no {source}.")
    if library is not None and (source == library or library in source.parents):
        raise QfotoError(
            f"{source} is in the library itself. To bring in photos put there by hand, use: qfoto scan"
        )
    found = Found(source if source.is_dir() else source.parent)
    if source.is_file():
        beside = [source.parent / name for name in os.listdir(source.parent)]
        _folder([source], [p for p in beside if _is_sidecar(p)], config, found)
        return found

    def refused(error: OSError) -> None:
        found.failed.append((Path(error.filename), error.strerror or "it could not be opened"))

    for at, folders, names in os.walk(source, onerror=refused):
        here = Path(at)
        for name in sorted(folders):
            if name.startswith("."):
                found.left.append((here / name, HIDDEN))
            elif Path(name).suffix.lower() in PACKAGES:
                found.left.append((here / name, package(here / name)))
            elif library is None or (here / name).resolve() != library:
                continue
            folders.remove(name)
        folders.sort(key=_natural)
        files = [here / name for name in sorted(names, key=_natural)]
        found.left += [(path, HIDDEN) for path in files if path.name.startswith(".")]
        files = [path for path in files if not path.name.startswith(".")]
        beside = [path for path in files if _is_sidecar(path)]
        _folder([path for path in files if not _is_sidecar(path)], beside, config, found)
    return found


def _folder(files: list[Path], beside: list[Path], config: Config, found: Found) -> None:
    kinds: dict[Path, Kind] = {}
    for path in files:
        try:
            kind = kind_of(path, config)
        except OSError as error:
            if path.suffix and not named_a_picture(path):
                found.left.append((path, UNSUPPORTED))
            else:
                found.failed.append((path, error.strerror or str(error)))
            continue
        if kind is None:
            found.left.append((path, no_kind(path)))
        else:
            kinds[path] = kind
    with_jpeg = {path.stem.lower() for path, kind in kinds.items() if kind.content == "jpg"}
    sidecars = defaultdict(list)  # by the name they are for, of a file or only its stem
    for path in beside:
        sidecars[path.stem.lower()].append(path)
    used: set[Path] = set()
    for path, kind in kinds.items():
        if path.suffix.lower().lstrip(".") in RAW and path.stem.lower() in with_jpeg:
            if kind.content != "jpg":
                found.left.append((path, PAIRED))
                continue
        own = tuple(sidecars[path.name.lower()] + sidecars[path.stem.lower()])
        used.update(own)
        found.photos.append(Photo(path, kind, own))
    found.left += [(path, ALONE) for path in beside if path not in used]


def named_a_picture(path: Path) -> bool:
    return path.suffix.lower().lstrip(".") in PICTURES


def no_kind(path: Path) -> str:
    """Why a file is left that the library does not take in: whether it is a photo or video at all,
    by its name or by its content."""
    return OTHER_KIND if named_a_picture(path) or content_of(path) else UNSUPPORTED


def package(path: Path) -> str:
    return PACKAGE if path.suffix.lower() in PHOTO_PACKAGES else OTHER_PACKAGE


def _is_sidecar(path: Path) -> bool:
    return path.suffix.lower() == ".xmp"


def _natural(name: str) -> list[tuple[int, str]]:
    """Sort `x 2` before `x 10`."""
    parts: list[tuple[int, str]] = []
    digits = ""
    for letter in name.lower() + "\0":
        if letter.isdecimal() and letter.isascii():
            digits += letter
            continue
        if digits:
            parts.append((int(digits), ""))
            digits = ""
        parts.append((-1 if letter == "\0" else 1 << 60, letter))
    return parts
