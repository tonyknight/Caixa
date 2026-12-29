"""What files and folders are called (Rules, section 2). A video keeps its name, but for a number when another has it."""

from __future__ import annotations

import errno
import os
import re
import shutil
import unicodedata
from itertools import count
from pathlib import Path
from typing import Callable, Iterator

from qvideo.errors import QvideoError

LETTERS, BYTES = 120, 240  # the name of a folder that qvideo makes has at most
LONGEST = 255  # bytes in a name, on every disk
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\.|$)", re.IGNORECASE | re.ASCII)
SIGNS = str.maketrans(
    {
        "/": "-",
        "\\": "-",
        "|": "-",
        '"': "'",
        "?": "",
        "*": "",
        "<": "",
        ">": "",
        "\n": " ",
        "\t": " ",
    }
)


def inside(text: str) -> str:
    """A title or a name as a part of a file's name: without the signs that some disks refuse."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"\s*:\s+", " - ", text).replace(":", "-").translate(SIGNS)
    text = "".join(one for one in text if unicodedata.category(one) != "Cc")
    return re.sub(r" {2,}", " ", text).strip()


def folder(text: str) -> str:
    """The name of a folder, or of a file without its ending."""
    return _whole(cut(inside(text)))


def _whole(name: str) -> str:
    name = name.strip().rstrip(". ")
    if name.startswith("."):
        name = "_" + name[1:]
    return f"{name}_" if not name or RESERVED.match(name) else name


def cut(name: str) -> str:
    """As much of a name as is not too long, up to the end of a word where it can be."""

    def fits(text: str) -> bool:
        return len(text) <= LETTERS and len(text.encode()) <= BYTES

    if fits(name):
        return name
    short = name
    while not fits(short):
        short = short[:-1]
    at = short.rfind(" ")
    if at > len(short) // 2 and name[len(short) : len(short) + 1] != " ":
        short = short[:at]
    return short.rstrip(" ,;-(&")


def choices(name: str) -> Iterator[str]:
    """A name, then `<stem> 2.<ext>`, `<stem> 3.<ext>` and so on, for as long as they are taken."""
    yield name
    stem, ending = os.path.splitext(name)
    for number in count(2):
        behind = f" {number}{ending}"
        while len((stem + behind).encode()) > LONGEST:
            stem = stem[:-1]
        yield stem + behind


def place(
    ours: Path, to: Path, name: str, taken: Callable[[Path], bool] = lambda path: False
) -> Path:
    """Move a file of our own into a folder, under the first name that is free.

    The name is taken in one step that never replaces anything, so names that differ only in capitals
    are safe on disks that do not tell them apart. `taken` may refuse a name that is free on the disk.
    """
    to.mkdir(parents=True, exist_ok=True)
    for chosen in choices(name):
        target = to / chosen
        if taken(target):
            continue
        try:
            put(ours, target)
        except FileExistsError:
            continue
        return target
    raise AssertionError("there is always another number")


NO_LINKS = {errno.EPERM, errno.EOPNOTSUPP, errno.ENOTSUP, errno.ENOSYS, errno.EXDEV, errno.EMLINK}


def put(ours: Path, target: Path) -> None:
    """Give a file of our own another name, and never replace anything."""
    try:
        os.link(ours, target)  # (fails when the name is taken; a rename would replace)
    except FileExistsError:
        raise
    except OSError as error:
        if error.errno not in NO_LINKS and os.name != "nt":
            raise
        # A disk without links, such as exFAT: take the name with an empty file, then fill it.
        os.close(os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
        try:
            os.replace(ours, target)
        except OSError:
            try:
                shutil.copyfile(ours, target)
                ours.unlink()
            except BaseException:
                target.unlink(missing_ok=True)
                raise
    else:
        ours.unlink()


def tidy(folder: Path, stop: Path) -> None:
    """Remove a folder that has nothing left in it, and those above it, up to `stop`."""
    try:
        while folder != stop and folder.is_dir() and set(os.listdir(folder)) <= {".DS_Store"}:
            (folder / ".DS_Store").unlink(missing_ok=True)
            folder.rmdir()
            folder = folder.parent
    except OSError:
        pass  # (it is in use, or someone put something there just now)


def as_stored(path: Path, root: Path) -> str:
    """A file's path as the database writes it: from the vault, with `/`, composed (NFC)."""
    try:
        within = path.relative_to(root)
    except ValueError as error:
        raise QvideoError(f"{path} is not in {root}.") from error
    return unicodedata.normalize("NFC", within.as_posix())


def behind(video: Path, other: Path) -> str:
    """What stands behind a video's name in that of a file beside it: `.jpg`, `.en.srt`, `.mpg.xmp`."""
    stem, name = (unicodedata.normalize("NFC", one) for one in (video.stem, other.name))
    return name[len(stem) :]


def beside(video: Path, behind: str) -> Path:
    """The file beside a video that has its name, and this behind it."""
    return video.with_name(video.stem + behind)
