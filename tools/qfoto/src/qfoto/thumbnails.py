"""The two thumbnails of every photo (Rules, section 7)."""

from __future__ import annotations

import os
import unicodedata
from dataclasses import dataclass, field
from io import BytesIO
from itertools import islice
from pathlib import Path
from typing import Callable, Iterable, Iterator, NamedTuple

from PIL import Image

from qfoto import convert, live, pictures, rows, video
from qfoto.database import now
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool
from qfoto.files import write_bytes
from qfoto.kinds import content_of
from qfoto.library import Library
from qfoto.parallel import Workers

VERSION = 3  # thumbnail_spec_version


class Size(NamedTuple):
    folder: str
    longest: int  # pixels of the longest side, or the photo's own if smaller
    quality: int


LARGE = Size("large", 1080, 70)
SMALL = Size("small", 400, 55)
# A JPEG can be read at half its size, twice as fast. That still leaves enough to draw a sharp
# thumbnail from, and most cameras' photos (4000 pixels or a little more) qualify.
ENOUGH = LARGE.longest * 9 // 5
VIDEOS = ("mov", "mp4", "avi")


class Drawn(NamedTuple):
    """Both thumbnails, and the size of the photo they were drawn from."""

    large: bytes
    small: bytes
    size: tuple[int, int]


def draw(path: Path, content: str, tool: Exiftool) -> Drawn:
    """Draw both thumbnails of a photo or a video."""
    if content in VIDEOS:
        image, profile = pictures.plain(video.still(path), None)
        size = image.size
    else:
        image, profile, size = convert.picture(path, content, tool, least=ENOUGH)
    large = pictures.in_srgb(_no_longer(image, LARGE.longest), profile)
    return Drawn(_jpeg(large, LARGE), _jpeg(_no_longer(large, SMALL.longest), SMALL), size)


def _no_longer(image: Image.Image, longest: int) -> Image.Image:
    share = longest / max(image.size)
    if share >= 1:
        return image
    size = (max(1, round(image.width * share)), max(1, round(image.height * share)))
    return image.resize(size, Image.Resampling.LANCZOS)


def _jpeg(image: Image.Image, size: Size) -> bytes:
    out = BytesIO()
    image.save(out, "JPEG", quality=size.quality, optimize=True, icc_profile=pictures.srgb())
    return out.getvalue()


# --- where they are ---


def name_of(file_path: str, photo_id: int) -> tuple[str, bool]:
    """The path of a photo's thumbnails below the folder of their size: the photo's own, with `.jpg`
    after its whole name. Says too whether that name was too long and had to be another."""
    folder, _, name = file_path.rpartition("/")
    own = f"{name}.jpg"
    long = len(own.encode()) > 255
    if long:
        end = f"~{photo_id}.jpg"
        own = name.encode()[: 255 - len(end)].decode("utf-8", "ignore") + end
    return f"{folder}/{own}" if folder else own, long


def paths(folder: Path, name: str) -> tuple[Path, Path]:
    """Where the large and the small thumbnail of that name are, in a library's own folder."""
    return folder / "thumbs" / LARGE.folder / name, folder / "thumbs" / SMALL.folder / name


# --- making them again ---


@dataclass
class Report:
    """What `refresh` did."""

    made: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)  # which photo, and why
    videos_waiting: int = 0  # with no picture, because FFmpeg is not installed
    stopped: bool = False
    photos: set[int] = field(default_factory=set)  # those drawn, or that could not be


class _Wanted(NamedTuple):
    photo_id: int
    path: str
    name: str
    long: bool


def refresh(
    library: Library,
    *,
    workers: int | None = None,
    progress: Callable[[int, int, str], None] | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Report:
    """Make the thumbnails that are not made yet, are gone, or are of an older specification. One
    that failed is tried again only once its photo has changed."""
    report = Report()
    wanted = list(_wanted(library, report))
    done = 0

    with Workers(workers) as pool:
        pool.expect(len(wanted))
        for some in pool.in_order(
            lambda some: pool.do(_make, some, library.root, library.folder),
            _some(wanted, 8),
            cancelled,
        ):
            with library.database:
                for one, drawn in some:
                    failed = drawn if isinstance(drawn, str) else None
                    name = one.name if one.long else None
                    rows.set_thumbnails(
                        library.database, one.photo_id, VERSION, now(), failed, name
                    )
                    if not isinstance(drawn, str):
                        rows.set_size(library.database, one.photo_id, drawn)
                    report.photos.add(one.photo_id)
                    if failed:
                        report.failed.append((one.path, failed))
                    else:
                        report.made += 1
            done += len(some)
            if progress is not None:
                progress(done, len(wanted), some[-1][0].path)
        report.stopped = done < len(wanted)
    return report


def _make(
    some: list[_Wanted], root: Path, folder: Path, tool: Exiftool
) -> list[tuple[_Wanted, tuple[int, int] | str]]:
    """Make the thumbnails of a few photos: how large each photo is, or why it has none."""
    made: list[tuple[_Wanted, tuple[int, int] | str]] = []
    for one in some:
        try:
            path = root / one.path
            drawn = draw(path, content_of(path) or "", tool)
            for file, data in zip(paths(folder, one.name), (drawn.large, drawn.small)):
                write_bytes(file, data)
            made.append((one, drawn.size))
        except (OSError, QfotoError) as error:
            made.append((one, said(error)))
    return made


def said(error: Exception) -> str:
    return (error.strerror if isinstance(error, OSError) else None) or str(error)


def _wanted(library: Library, report: Report) -> Iterator[_Wanted]:
    there = [_listed(library.thumbnails / size.folder) for size in (LARGE, SMALL)]
    ffmpeg = video.find() is not None
    for photo_id, path, kind, status, version in library.database.execute(
        "SELECT photo_id, file_path, media_kind, thumbnail_status, thumbnail_spec_version"
        f" FROM cx_photo JOIN cx_photo_status USING (photo_id) WHERE missing_since IS NULL AND NOT {live.CLIP}"
        " ORDER BY photo_id"
    ).fetchall():
        name, long = name_of(path, photo_id)
        if status == "error" and version == VERSION:
            continue
        if status == "ok" and version == VERSION and all(name in one for one in there):
            continue
        if kind == "video" and not ffmpeg:
            report.videos_waiting += 1
            continue
        yield _Wanted(photo_id, path, name, long)


def move(library: Library, photo_id: int, old: str, new: str) -> None:
    """A photo has another path: its thumbnails go with it. One that is not there is made later."""
    (before, _), (after, long) = name_of(old, photo_id), name_of(new, photo_id)
    for file, to in zip(paths(library.folder, before), paths(library.folder, after)):
        if file.is_file():
            to.parent.mkdir(parents=True, exist_ok=True)
            os.replace(file, to)
    library.database.execute(
        "UPDATE cx_photo_status SET thumbnail_path_override = ? WHERE photo_id = ?",
        (after if long else None, photo_id),
    )


def tidy(library: Library) -> int:
    """Remove thumbnails that belong to no photo, and folders left empty; says how many files."""
    ours = {
        name_of(path, photo_id)[0]
        for photo_id, path in library.database.execute("SELECT photo_id, file_path FROM cx_photo")
    }
    removed = 0
    for size in (LARGE, SMALL):
        top = library.thumbnails / size.folder
        for folder, _, files in os.walk(top, topdown=False):
            for file in files:
                name = _below(top, folder, file)
                if name not in ours and unicodedata.normalize("NFC", name) not in ours:
                    Path(folder, file).unlink(missing_ok=True)
                    removed += 1
            if folder != str(top) and not os.listdir(folder):
                os.rmdir(folder)
    return removed


def _listed(top: Path) -> set[str]:
    """Every file below a folder, by its path from there."""
    found: set[str] = set()
    for folder, _, files in os.walk(top):
        found.update(_below(top, folder, file) for file in files)
    return found | {unicodedata.normalize("NFC", one) for one in found if not one.isascii()}


def _below(top: Path, folder: str, file: str) -> str:
    within = folder[len(str(top)) + 1 :].replace(os.sep, "/")
    return f"{within}/{file}" if within else file


def _some(items: Iterable[_Wanted], many: int) -> Iterator[list[_Wanted]]:
    remaining = iter(items)
    while some := list(islice(remaining, many)):
        yield some
