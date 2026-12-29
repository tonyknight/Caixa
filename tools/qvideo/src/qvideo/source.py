"""What is in a folder: the files that may be videos, and what lies beside each. What is none is only counted (Rules, section 9)."""

from __future__ import annotations

import os
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Sequence

from qvideo.errors import QvideoError
from qvideo.film import VIDEO

# Folders that macOS shows as one file. What is inside belongs to the program that made them.
PACKAGES = {
    ".photoslibrary", ".photolibrary", ".aplibrary", ".migratedphotolibrary", ".musiclibrary", ".tvlibrary", ".app", ".band", ".logicx", ".imovielibrary",
    ".imovieproject", ".rcproject", ".fcpbundle", ".fcpproject", ".theater", ".itlp", ".ite", ".lrdata", ".lrlibrary", ".cocatalog", ".bundle",
}  # fmt: skip

# Endings of what is surely no video. Anything else is looked into, whatever its ending says.
OTHER = frozenset(
    "3fr aac ai aif aiff alac ape arw ass avif bak bat bmp cda cr2 cr3 csv ctl cue db dll dng doc docx dts eps epub exe flac gif gz heic heif hif"
    " htm html ico idx ifo ini bup iso itl jpe jpeg jpg js json jxl key lnk log lrv m3u m3u8 m4a m4b md mid midi moff modd mp3 nef nfo numbers odt"
    " ogg opus orf pages part pdf pict pls plist png ppt pptx psd py raf raw rar rtf rw2 sh sfv smi srt ssa sub svg tar tga thm tif tiff torrent"
    " txt url vtt wav webloc webp wma wpl xls xlsx xml xmp xspf yaml yml zip 7z crdownload aae dmg pkg css woff woff2 ttf otf".split()
)

PICTURES = ("jpg", "jpeg", "png", "webp")
SUBTITLES = ("srt", "vtt", "ass", "sub", "idx")
BESIDE = frozenset((*PICTURES, "xmp", *SUBTITLES))
PHOTOS = ("heic", "heif", "jpg", "jpeg")  # which a phone may have taken with a clip
ABOUT = "about.md"  # what is known of an artist
PORTRAIT = re.compile(r"artist\.(jpe?g|png|webp)", re.IGNORECASE)  # their picture
LANGUAGE = re.compile(r"\.[a-z]{2,3}(?:[-_][a-z]{2,4})?(?:\.(?:forced|sdh|cc))?|\.(?:forced|sdh|cc)", re.IGNORECASE)  # fmt: skip


@dataclass(frozen=True)
class Candidate:
    """A file that may be a video."""

    path: Path
    beside: tuple[Path, ...] = ()  # what lies beside it and belongs to it
    photos: tuple[Path, ...] = ()  # those of the same name, of which it may be the clip


@dataclass
class Found:
    """What a folder holds."""

    folder: Path
    files: list[Candidate] = field(default_factory=list)  # those that may be videos
    failed: list[tuple[Path, str]] = field(default_factory=list)  # folders that cannot be opened
    abouts: list[Path] = field(default_factory=list)  # texts about someone
    others: int = 0  # files that are no video and belong to none


def natural(name: str) -> list[tuple[int, str]]:
    """Sorts `2 Salt` before `10 Fog`."""
    return [
        (int(one), "") if one.isdecimal() and one.isascii() else (1 << 60, one)
        for one in re.split(r"([0-9]+)", name.casefold())
        if one
    ]


def _name(name: str) -> str:
    return unicodedata.normalize("NFC", name).casefold()


def ending(name: str) -> str:
    return os.path.splitext(name)[1][1:].lower()


def beside(folder: Path, names: Iterable[str]) -> dict[str, tuple[list[Path], list[Path]]]:
    """For each file of a folder that may be a video: what belongs to it, and the photos of its name.

    `(1994) Summer.jpg`, `(1994) Summer.en.srt` and `(1994) Summer.mpg.xmp` belong to `(1994) Summer.mpg`. Of two videos
    with one name the first has them.
    """
    names = sorted(names, key=natural)
    found: dict[str, tuple[list[Path], list[Path]]] = {one: ([], []) for one in names if ending(one) not in OTHER}  # fmt: skip
    owners: dict[str, str] = {}
    for name in found:
        owners.setdefault(_name(name), name)
        if ending(name) in VIDEO:
            owners.setdefault(_name(os.path.splitext(name)[0]), name)
    for name in names:
        kind, stem = ending(name), os.path.splitext(name)[0]
        if kind not in BESIDE and kind not in PHOTOS:
            continue
        owner = owners.get(_name(stem))
        if owner is None and kind in SUBTITLES:
            tried = (stem[: mark.start()] for mark in LANGUAGE.finditer(stem) if mark.end() == len(stem))  # fmt: skip
            owner = next((one for of in tried if (one := owners.get(_name(of)))), None)
        if owner is None:
            continue
        if kind in BESIDE:
            found[owner][0].append(folder / name)
        if kind in PHOTOS:
            found[owner][1].append(folder / name)
    return found


def look(source: Path, but: Path | None = None) -> Found:
    """The files in a folder, all the way down, in the order of their names; or one file alone. Whatever begins
    with a dot is passed by, and so is `but`."""
    source = source.expanduser().resolve()
    if not source.exists():
        raise QvideoError(f"There is no {source}.")
    alone = source if source.is_file() else None
    found = Found(source.parent if alone else source)

    def refused(error: OSError) -> None:
        found.failed.append((Path(error.filename), error.strerror or "it could not be opened"))

    for at, folders, names in os.walk(found.folder, onerror=refused):
        here = Path(at)
        folders[:] = [] if alone else within(folders, lambda one: here / one != but)
        shown = [one for one in names if not one.startswith(".")]
        there = beside(here, shown)
        for name, (belong, photos) in there.items():
            if alone is None or here / name == alone:
                found.files.append(Candidate(here / name, tuple(belong), tuple(photos)))
        found.abouts += [here / one for one in shown if one.casefold() == ABOUT]
        belongs = {one for some, _photos in there.values() for one in some}
        found.others += sum(one not in there and here / one not in belongs for one in names)
    if alone and not found.files:  # (its ending says that it is something else)
        found.files, found.others = [Candidate(alone)], 0
    return found


def named(source: Path, files: Iterable[Path | str]) -> Found:
    """Only these files of a folder, as another program names them, those that are there. Sidecars and subtitles belong to them; a
    picture beside one is a photo of its own, and so none of them is asked whether it is a photo's clip.
    """
    source = source.expanduser().resolve()
    wanted: dict[Path, set[str]] = defaultdict(set)
    for one in files:
        path = source / one
        folder = path.parent.resolve()
        if not folder.is_relative_to(source):
            raise QvideoError(f"{path} is not in {source}.")
        wanted[folder].add(path.name)
    found = Found(source)
    for folder, names in sorted(wanted.items()):
        try:
            there = beside(folder, [one for one in os.listdir(folder) if not one.startswith(".")])
        except FileNotFoundError:
            continue
        except OSError as error:
            found.failed.append((folder, error.strerror or "it could not be opened"))
            continue
        for name, (belong, _photos) in there.items():
            if name in names:
                its = tuple(one for one in belong if ending(one.name) not in PICTURES)
                found.files.append(Candidate(folder / name, its))
    return found


def within(folders: Sequence[str], may: Callable[[str], bool] = lambda one: True) -> list[str]:
    """Those of a folder's folders that are read: not the hidden ones, nor the libraries of other programs."""
    return sorted(
        (
            one
            for one in folders
            if not one.startswith(".")
            and os.path.splitext(one)[1].lower() not in PACKAGES
            and may(one)
        ),
        key=natural,
    )
