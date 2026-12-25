"""What is in a folder: the files that may be audio. What is none is only counted (Rules, section 8)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from qaudio.errors import QaudioError
from qaudio.sound import AUDIO

# Folders that macOS shows as one file. What is inside belongs to the program that made them.
PACKAGES = {
    ".musiclibrary", ".photoslibrary", ".photolibrary", ".aplibrary", ".tvlibrary", ".app", ".band", ".logicx", ".imovielibrary",
    ".fcpbundle", ".itlp", ".ite", ".lrdata",
}  # fmt: skip

# Endings of what is surely no audio. Anything else is looked into, whatever its ending says.
OTHER = frozenset(
    "ape_ asx avi bak bat bmp cda css csv cue db dll doc docx epub exe gif htm html ico indd ini itc itc2 itdb itl jpeg jpg js json"
    " lnk lrc log m3u m3u8 md md5 mid midi mkv mov mpeg mpg nfo opml pages pdf pict plist pls png psd rar rtf sfv srt svg tif tiff"
    " torrent txt url vob webm webp wmv wpl xlsx xml xspf yaml yml zip 7z gz tar dmg iso".split()
)

LISTS = (".m3u", ".m3u8")

# What the cover of the songs in a folder is called.
ABOUT = "about.md"  # what is known of an artist, an album or a show
PORTRAIT = re.compile(r"(?:artist|show)\.(?:jpe?g|png|webp)", re.IGNORECASE)  # and their picture
NAMED = re.compile(r"(?:cover|folder|front|albumart.*)\.(?:jpe?g|png|webp)", re.IGNORECASE)


@dataclass
class Found:
    """What a folder holds."""

    folder: Path
    files: list[Path] = field(default_factory=list)  # those that may be audio
    failed: list[tuple[Path, str]] = field(default_factory=list)  # folders that cannot be opened
    others: int = 0  # files that are no audio
    pictures: list[Path] = field(
        default_factory=list
    )  # of those, the covers of what lies beside them
    lists: list[Path] = field(default_factory=list)  # and the lists of other programs
    portraits: list[Path] = field(default_factory=list)  # pictures of artists and shows
    abouts: list[Path] = field(default_factory=list)  # and the texts about someone


def natural(name: str) -> list[tuple[int, str]]:
    """Sorts `2 Salt` before `10 Fog`."""
    return [
        (int(one), "") if one.isdecimal() and one.isascii() else (1 << 60, one)
        for one in re.split(r"([0-9]+)", name.casefold())
        if one
    ]


def named_audio(path: Path) -> bool:
    return path.suffix[1:].lower() in AUDIO


def look(source: Path, but: Path | None = None) -> Found:
    """Look all the way down a folder, or at one file; `but`: a folder that is passed by."""
    source = source.expanduser().resolve()
    if not source.exists():
        raise QaudioError(f"There is no {source}.")
    if source.is_file():
        return Found(source.parent, [source])
    found = Found(source)

    def refused(error: OSError) -> None:
        found.failed.append((Path(error.filename), error.strerror or "it could not be opened"))

    for at, folders, names in os.walk(source, onerror=refused):
        here = Path(at)
        folders[:] = sorted(
            (
                one
                for one in folders
                if not one.startswith(".")
                and Path(one).suffix.lower() not in PACKAGES
                and (but is None or here / one != but)
            ),
            key=natural,
        )
        for name in sorted(names, key=natural):
            path = here / name
            if name.startswith(".") or path.suffix[1:].lower() in OTHER:
                found.others += 1
                if NAMED.fullmatch(name):
                    found.pictures.append(path)
                if PORTRAIT.fullmatch(name):
                    found.portraits.append(path)
                if name.lower() == ABOUT:
                    found.abouts.append(path)
                if path.suffix.lower() in LISTS and not name.startswith("."):
                    found.lists.append(path)
            else:
                found.files.append(path)
    return found
