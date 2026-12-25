"""Where a photo is filed, and what it is called (Rules, sections 2 and 3)."""

from __future__ import annotations

import errno
import os
import re
import shutil
import unicodedata
from itertools import count
from pathlib import Path
from typing import Callable, Iterator

from qfoto.config import Config
from qfoto.dates import Date
from qfoto.errors import QfotoError
from qfoto.months import MONTHS

UNDATED = "Undated"
LONGEST = 255  # bytes in a file's name, on the disks people use
DATED = re.compile(r"\((\d{4}-\d\d-\d\d)\) (\d\d-\d\d-\d\d) \[\d{3}\](?: \d+)?", re.ASCII)


def folder(date: Date | None, config: Config, kind: str = "photo") -> str:
    """The folder for a date, from the Master Folder down: `2023/7 - July`."""
    top = config.video_folder if kind == "video" else config.photo_folder
    parts = [] if top in (".", "") else [top.strip("/")]
    if date is None:
        parts.append(UNDATED)
    else:
        parts.append(f"{date.year:04}")
        if date.month is not None:
            month = MONTHS[config.month_language][date.month - 1]
            parts.append(month if config.tree_style == "simple" else f"{date.month} - {month}")
    return "/".join(parts)


def name(date: Date | None, original: str, fingerprint: str, naming: str = "date") -> str:
    """The file's name: `(2023-07-04) 18-30-05 [042].JPG`, or as much of that as is known."""
    if date is None or naming == "original":
        return original
    if date.second is not None:
        clock = date.whole[11:].replace(":", "-")
        digits = date.fraction or digits_of(fingerprint)
        return f"({date.whole[:10]}) {clock} [{digits}]{os.path.splitext(original)[1]}"
    known = f"({date.whole[:10]}) "
    if date.minute is not None:
        known += date.whole[11:].replace(":", "-") + " "
    return original if original.startswith(known) else _fit(known + original)


def digits_of(fingerprint: str) -> str:
    """The three digits of a photo with no fraction of a second, from its original fingerprint."""
    return f"{int(fingerprint[:8], 16) % 1000:03}"


def second_of(file_name: str) -> str | None:
    """What photos taken in the same second share in a name: its date, time and extension."""
    stem, extension = os.path.splitext(file_name)
    found = DATED.fullmatch(stem)
    return f"{found[1]} {found[2]}{extension.lower()}" if found else None


def _fit(whole: str, addition: str = "") -> str:
    """A name with something added before its extension, cut where it would be too long."""
    stem, extension = os.path.splitext(whole)
    room = LONGEST - len((addition + extension).encode())
    while len(stem.encode()) > room:
        stem = stem[:-1]
    return stem + addition + extension


def choices(file_name: str) -> Iterator[str]:
    """A name, then `<stem> 2.<ext>`, `<stem> 3.<ext>` and so on, for as long as they are taken."""
    yield _fit(file_name)
    for number in count(2):
        yield _fit(file_name, f" {number}")


RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\.|$)", re.IGNORECASE | re.ASCII)


def safe(name: str) -> str:
    """Words someone chose, such as a tag, as the name of a folder on any disk people use."""
    name = re.sub(r'[\x00-\x1f\x7f/\\:*?"<>|]', "-", unicodedata.normalize("NFC", name))
    name = name.strip().rstrip(". ")
    if name.startswith("."):
        name = "_" + name[1:]
    if not name or RESERVED.match(name):
        name += "_"
    while len(name.encode()) > LONGEST:
        name = name[:-1]
    return name


def place(
    file: Path, to: Path, file_name: str, taken: Callable[[Path], bool] = lambda path: False
) -> Path:
    """Move a file of our own into a folder, under the first name that is free.

    The name is taken in one step that never replaces anything, so many workers can do this at once,
    and so names that differ only in capitals are safe on disks that do not tell them apart. `taken`
    may refuse a name that is free on the disk.
    """
    to.mkdir(parents=True, exist_ok=True)
    for chosen in choices(file_name):
        target = to / chosen
        if taken(target):
            continue
        try:
            _move_without_replacing(file, target)
        except FileExistsError:
            continue
        return target
    raise AssertionError("there is always another number")


NO_LINKS = {errno.EPERM, errno.EOPNOTSUPP, errno.ENOTSUP, errno.ENOSYS, errno.EXDEV, errno.EMLINK}


def _move_without_replacing(file: Path, target: Path) -> None:
    try:
        os.link(file, target)  # (fails when the name is taken; a rename would replace)
    except FileExistsError:
        raise
    except OSError as error:
        if error.errno not in NO_LINKS and os.name != "nt":
            raise
        # A disk without links, such as exFAT: take the name with an empty file, then fill it.
        os.close(os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
        try:
            os.replace(file, target)
        except OSError:
            try:
                shutil.copyfile(file, target)
                file.unlink()
            except BaseException:
                target.unlink(missing_ok=True)
                raise
    else:
        file.unlink()


def as_stored(path: Path, root: Path) -> str:
    """A file's path as the database writes it: from the Master Folder, with `/`, composed (NFC)."""
    try:
        inside = path.relative_to(root)
    except ValueError as error:
        raise QfotoError(f"{path} is not in {root}.") from error
    return unicodedata.normalize("NFC", inside.as_posix())
