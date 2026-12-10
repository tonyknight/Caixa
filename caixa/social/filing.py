"""Filing a social export's pictures and videos in the box (Social, R3, D6–D8).

    Social/<Platform>/Photos/<Album>/(YYYY-MM-DD) HH-MM-SS.<ext>
    Social/<Platform>/Videos/(YYYY-MM-DD) HH-MM-SS.<ext>

An album's folder is named as the platform shows the album, made safe for every file system; two
albums of one name are told apart by their year. A picture's date is its post's (D7), in the
computer's local time zone (the owner's), and names the file.

Filing (`file_export`) works on the Workers setting's threads, each picture and video at once: it is
hashed; HEIC, PNG and WebP become JPEG at quality 85 (white behind what was see-through; a moving
picture is kept as it is), as Chattr has always archived pictures; the post's date
(`DateTimeOriginal`, `OffsetTimeOriginal`) and place (GPS) are written inside, never an IP address; a
small thumbnail is made for the pages in `.data/social/<platform>/`. All of that happens in a
staging folder under `.caixa/work/social/`; moving each file into place, and naming it, is done on
one thread, in date order, so pictures of the same second are numbered the same way every time
(` 2`, ` 3`). A picture already filed (the same SHA-256 of the export's file) is not filed again.

Metadata is written with exiftool when it is installed. Without it, a JPEG Caixa makes, or one with
no EXIF of its own, still gets its date and place (Pillow); the others are filed without them, the
gap is counted, and importing again once exiftool is installed writes them.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import Future
from dataclasses import dataclass, field
from datetime import datetime, timezone, tzinfo
from pathlib import Path
from typing import Any, Callable, Mapping, Optional

from chattr.attachment_manager import safe_name

from caixa.parallel import in_parallel
from caixa.social.model import Album, Export

#: The platforms' folders in the box, by platform.
PLATFORM_NAMES = {"facebook": "Facebook", "instagram": "Instagram"}
PHOTOS = "Photos"
VIDEOS = "Videos"


def platform_folder(platform: str) -> str:
    """`Social/Facebook`: where a platform's files and pages are, relative to the box."""
    return f"Social/{PLATFORM_NAMES.get(platform, safe_name(platform.title(), 'Other'))}"


def _year(album: Album, export: Export) -> Optional[int]:
    if album.modified:
        return datetime.fromtimestamp(album.modified).year
    dates = export.dates()
    found = [dates[k] for k in album.media if k in dates]
    return datetime.fromtimestamp(min(found)).year if found else None


def album_folders(export: Export, known: Optional[Mapping[str, str]] = None) -> dict[str, str]:
    """Each album's folder (relative to the box), by the album's `source_id`. `known` holds the
    folders already given (by an earlier import); they are kept."""
    known = dict(known or {})
    base = f"{platform_folder(export.platform)}/{PHOTOS}"
    folders: dict[str, str] = {a.source_id: known[a.source_id] for a in export.albums if a.source_id in known}
    taken = {f.casefold() for f in folders.values()} | {f.casefold() for f in known.values()}
    fresh = [a for a in export.albums if a.source_id not in folders]
    by_name: dict[str, list[Album]] = defaultdict(list)
    for album in fresh:
        by_name[safe_name(album.name, "Album").casefold()].append(album)
    for album in fresh:
        name = safe_name(album.name, "Album")
        if len(by_name[name.casefold()]) > 1 or f"{base}/{name}".casefold() in taken:
            year = _year(album, export)
            name = f"{name} ({year})" if year else name
        candidate, number = f"{base}/{name}", 2
        while candidate.casefold() in taken:
            candidate, number = f"{base}/{name} {number}", number + 1
        folders[album.source_id] = candidate
        taken.add(candidate.casefold())
    return folders


def local(timestamp: int, zone: Optional[tzinfo] = None) -> datetime:
    """The moment in the computer's time zone (or `zone`), aware of its offset."""
    return datetime.fromtimestamp(timestamp, zone) if zone else datetime.fromtimestamp(timestamp).astimezone()


def stem(moment: datetime) -> str:
    """A file's name without its suffix: `(2016-07-04) 21-30-00`."""
    return f"({moment:%Y-%m-%d}) {moment:%H-%M-%S}"


def offset(moment: datetime) -> str:
    """The moment's UTC offset as EXIF writes it: `-05:00`."""
    delta = moment.utcoffset()
    minutes = int(delta.total_seconds() // 60) if delta is not None else 0
    sign = "-" if minutes < 0 else "+"
    return f"{sign}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"


# --- Filing ----------------------------------------------------------------------------------------

#: Pictures not every device opens, filed as JPEG (as Chattr archives pictures).
CONVERTED = frozenset({".heic", ".heif", ".png", ".webp"})
JPEG_QUALITY = 85
THUMBNAIL = 480  # pixels on the longer side
STAGING = Path(".caixa") / "work" / "social"
THUMBNAILS = ".data/social"
_EXIF_IFD, _GPS_IFD = 0x8769, 0x8825
_DATE_TAKEN, _OFFSET_TAKEN = 0x9003, 0x9011


def _exiftool() -> Optional[str]:
    return shutil.which("exiftool")


@dataclass
class Filed:
    """A picture or video where it is in the box."""

    source_id: str
    kind: str  # photo or video
    sha256: str  # of the export's file
    path: str  # relative to the box
    taken: int  # the date written inside and in its name (D7), Unix seconds
    offset_minutes: int  # the local offset of that date
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    thumbnail: Optional[str] = None  # relative to the box
    reused: bool = False  # filed by an earlier import, or shown twice in this one


@dataclass
class Filing:
    """What filing an export did."""

    filed: dict[str, Filed] = field(default_factory=dict)  # by the media's `source_id`
    folders: dict[str, str] = field(default_factory=dict)  # each album's folder, by its `source_id`
    gaps: Counter[str] = field(default_factory=Counter)  # metadata, conversion, thumbnail, unreadable


@dataclass
class _Prepared:
    key: str
    sha256: str
    moment: datetime
    staged: Optional[Path] = None  # None: filed before, at `known`
    known: Optional[str] = None
    suffix: str = ""
    width: Optional[int] = None
    height: Optional[int] = None
    thumbnail: Optional[str] = None
    gaps: list[str] = field(default_factory=list)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _degrees(value: float) -> tuple[float, float, float]:
    value = abs(value)
    whole = int(value)
    minutes = int((value - whole) * 60)
    return float(whole), float(minutes), round(((value - whole) * 60 - minutes) * 60, 4)


def _exif(base: Any, moment: datetime, latitude: Optional[float], longitude: Optional[float]) -> Any:
    """Pillow EXIF with the date taken (replacing any) and, when known, the place."""
    from PIL import Image

    exif = base if base is not None else Image.Exif()
    details = exif.get_ifd(_EXIF_IFD)
    details[_DATE_TAKEN] = f"{moment:%Y:%m:%d %H:%M:%S}"
    details[_OFFSET_TAKEN] = offset(moment)
    if latitude is not None and longitude is not None:
        gps = exif.get_ifd(_GPS_IFD)
        gps[0] = b"\x02\x02\x00\x00"
        gps[1], gps[2] = ("N" if latitude >= 0 else "S"), _degrees(latitude)
        gps[3], gps[4] = ("E" if longitude >= 0 else "W"), _degrees(longitude)
    return exif


def _to_jpeg(source: Path, target: Path, moment: datetime, latitude: Optional[float],
             longitude: Optional[float]) -> bool:  # fmt: skip
    """`source` as a JPEG at `target`, its date and place inside; False when it cannot be (a moving
    picture is kept as it is), or cannot be read."""
    try:
        from PIL import Image

        if source.suffix.lower() in (".heic", ".heif"):
            import pillow_heif

            pillow_heif.register_heif_opener()
        with Image.open(source) as opened:
            if getattr(opened, "is_animated", False):
                return False
            image: Any = opened
            if image.mode in ("RGBA", "LA", "P", "PA"):
                image = image.convert("RGBA")
                background = Image.new("RGB", image.size, (255, 255, 255))
                background.paste(image, mask=image.split()[-1])
                image = background
            elif image.mode != "RGB":
                image = image.convert("RGB")
            exif = _exif(opened.getexif(), moment, latitude, longitude)
            image.save(target, "JPEG", quality=JPEG_QUALITY, optimize=True, exif=exif,
                       icc_profile=opened.info.get("icc_profile"))  # fmt: skip
        return True
    except Exception:  # an unreadable picture, or Pillow without HEIC support
        target.unlink(missing_ok=True)
        return False


def _date_bare_jpeg(path: Path, moment: datetime, latitude: Optional[float], longitude: Optional[float]) -> bool:
    """Put an EXIF block (date and place) into a JPEG that has none, leaving the picture as it is."""
    try:
        from PIL import Image

        with Image.open(path) as opened:
            if opened.format != "JPEG" or opened.info.get("exif"):
                return False
        payload = _exif(None, moment, latitude, longitude).tobytes()
        data = path.read_bytes()
        at = 4 + int.from_bytes(data[4:6], "big") if data[2:4] == b"\xff\xe0" else 2  # after JFIF
        block = b"\xff\xe1" + (len(payload) + 2).to_bytes(2, "big") + payload
        path.write_bytes(data[:at] + block + data[at:])
        return True
    except Exception:
        return False


def _write_metadata(path: Path, kind: str, moment: datetime, latitude: Optional[float],
                    longitude: Optional[float]) -> bool:  # fmt: skip
    """Write the date (and place) into a staged file; False when it could not be done."""
    tool = _exiftool()
    if tool is None:
        return kind == "photo" and _date_bare_jpeg(path, moment, latitude, longitude)
    if kind == "video":
        utc = moment.astimezone(timezone.utc)
        command = [tool, "-q", "-q", "-overwrite_original", "-api", "QuickTimeUTC",
                   f"-QuickTime:CreateDate={utc:%Y:%m:%d %H:%M:%S}",
                   f"-QuickTime:MediaCreateDate={utc:%Y:%m:%d %H:%M:%S}"]  # fmt: skip
        if latitude is not None and longitude is not None:
            command.append(f"-Keys:GPSCoordinates={latitude}, {longitude}")
    else:
        command = [tool, "-q", "-q", "-overwrite_original",
                   f"-DateTimeOriginal={moment:%Y:%m:%d %H:%M:%S}", f"-OffsetTimeOriginal={offset(moment)}"]  # fmt: skip
        if latitude is not None and longitude is not None:  # (signed: XMP, as in a GIF, has no refs)
            command += [f"-GPSLatitude={latitude}", f"-GPSLatitudeRef={'N' if latitude >= 0 else 'S'}",
                        f"-GPSLongitude={longitude}", f"-GPSLongitudeRef={'E' if longitude >= 0 else 'W'}"]  # fmt: skip
    try:
        return subprocess.run([*command, str(path)], capture_output=True, timeout=120).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _thumbnail(source: Path, kind: str, target: Path) -> tuple[bool, Optional[int], Optional[int]]:
    """A small JPEG of a picture (or a video's first frame) at `target`, unless it is there; and
    the source's size in pixels."""
    if kind == "video":
        return _video_thumbnail(source, target)
    try:
        from PIL import Image, ImageOps

        if source.suffix.lower() in (".heic", ".heif"):
            import pillow_heif

            pillow_heif.register_heif_opener()
        with Image.open(source) as opened:
            size = opened.size
            if not target.exists():
                image = ImageOps.exif_transpose(opened).convert("RGB")
                image.thumbnail((THUMBNAIL, THUMBNAIL))
                target.parent.mkdir(parents=True, exist_ok=True)
                partial = target.with_name(target.name + ".part")
                image.save(partial, "JPEG", quality=80, optimize=True)
                os.replace(partial, target)
        return True, size[0], size[1]
    except Exception:
        return target.exists(), None, None


def _video_thumbnail(source: Path, target: Path) -> tuple[bool, Optional[int], Optional[int]]:
    width = height = None
    probe = shutil.which("ffprobe")
    if probe:
        try:
            out = subprocess.run([probe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                                  "stream=width,height", "-of", "csv=p=0", str(source)],
                                 capture_output=True, text=True, timeout=60).stdout.strip()  # fmt: skip
            width, height = (int(n) for n in out.split(",")[:2])
        except (OSError, subprocess.SubprocessError, ValueError):
            width = height = None
    tool = shutil.which("ffmpeg")
    if target.exists() or not tool:
        return target.exists(), width, height
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.stem + ".part.jpg")
    try:
        done = subprocess.run([tool, "-loglevel", "error", "-y", "-i", str(source), "-frames:v", "1",
                               "-vf", f"scale='min({THUMBNAIL},iw)':-2", str(partial)],
                              capture_output=True, timeout=120)  # fmt: skip
        if done.returncode == 0 and partial.exists():
            os.replace(partial, target)
    except (OSError, subprocess.SubprocessError):
        pass
    partial.unlink(missing_ok=True)
    return target.exists(), width, height


def positions(export: Export) -> dict[str, tuple[Optional[float], Optional[float]]]:
    """Each picture's place: its own, else that of the earliest post that shows it with one."""
    found = {k: (m.latitude, m.longitude) for k, m in export.media.items()}
    for post in sorted(export.posts, key=lambda p: p.timestamp):
        if post.latitude is None or post.longitude is None:
            continue
        for key in post.media:
            if key in found and found[key][0] is None:
                found[key] = (post.latitude, post.longitude)
    return found


def file_export(
    root: Path,
    export: Export,
    workers: int = 1,
    known: Optional[Mapping[str, str]] = None,
    folders: Optional[Mapping[str, str]] = None,
    zone: Optional[tzinfo] = None,
    stop: Callable[[], bool] = lambda: False,
    progress: Optional[Callable[[int, int], None]] = None,
) -> Filing:
    """File every picture and video of `export` in the box at `root` (see the module text).

    `known` maps the SHA-256 of an export file already filed to its path in the box, `folders` the
    albums already given a folder; `zone` is the time zone names are in (the computer's by default).
    """
    root = Path(root)
    known = dict(known or {})
    result = Filing(folders=album_folders(export, folders))
    dates, places = export.dates(), positions(export)
    staging = root / STAGING / export.platform
    staging.mkdir(parents=True, exist_ok=True)
    videos = f"{platform_folder(export.platform)}/{VIDEOS}"
    shown: dict[str, int] = {}  # each picture's place in the first post that shows it
    for post in export.posts:
        for number, key in enumerate(post.media):
            shown.setdefault(key, number)
    order = sorted(export.media, key=lambda k: (dates.get(k, 0), shown.get(k, 0), k))
    by_sha: dict[str, Filed] = {}
    done = 0

    def moment_of(key: str) -> datetime:
        media = export.media[key]
        when = dates.get(key) or media.created or int(media.path.stat().st_mtime)
        return local(when, zone)

    def prepare(key: str) -> _Prepared:
        media = export.media[key]
        sha = _sha256(media.path)
        moment = moment_of(key)
        thumb = f"{THUMBNAILS}/{export.platform}/{sha}.jpg"
        if sha in known and (root / known[sha]).is_file():
            made, width, height = _thumbnail(root / known[sha], media.kind, root / thumb)
            return _Prepared(key, sha, moment, known=known[sha], width=width, height=height,
                             thumbnail=thumb if made else None)  # fmt: skip
        latitude, longitude = places.get(key, (None, None))
        suffix = media.path.suffix.lower()
        gaps: list[str] = []
        staged = staging / f"{sha}{'.jpg' if suffix in CONVERTED else '.jpeg' if suffix == '.jpg' else suffix}"
        written = False
        if media.kind == "photo" and suffix in CONVERTED:
            written = _to_jpeg(media.path, staged, moment, latitude, longitude)
            if not written:
                gaps.append("conversion")
                staged = staging / f"{sha}{suffix}"
        if not staged.exists():
            shutil.copyfile(media.path, staged)
        if not written and not _write_metadata(staged, media.kind, moment, latitude, longitude):
            gaps.append("metadata")
        made, width, height = _thumbnail(staged, media.kind, root / thumb)
        if not made:
            gaps.append("thumbnail")
        final = ".jpg" if staged.suffix == ".jpeg" else staged.suffix
        return _Prepared(key, sha, moment, staged=staged, suffix=final, width=width, height=height,
                         thumbnail=thumb if made else None, gaps=gaps)  # fmt: skip

    def place(prepared: _Prepared) -> str:
        media = export.media[prepared.key]
        folder = videos if media.kind == "video" else result.folders.get(media.album or "", videos)
        name, number = stem(prepared.moment), 1
        while True:
            candidate = f"{folder}/{name}{'' if number == 1 else f' {number}'}{prepared.suffix}"
            target = root / candidate
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(prepared.staged or "", target)
                return candidate
            if prepared.staged and _sha256(target) == _sha256(prepared.staged):  # filed before, unrecorded
                prepared.staged.unlink()
                return candidate
            number += 1

    def save(key: str, future: "Future[_Prepared]") -> None:
        nonlocal done
        done += 1
        if progress:
            progress(done, len(order))
        try:
            prepared = future.result()
        except OSError:
            result.gaps["unreadable"] += 1
            return
        media = export.media[key]
        latitude, longitude = places.get(key, (None, None))
        delta = prepared.moment.utcoffset()
        offset_minutes = int(delta.total_seconds() // 60) if delta is not None else 0
        twin = by_sha.get(prepared.sha256)
        if twin is not None:  # the same file shown twice in this export: one copy
            if prepared.staged:
                prepared.staged.unlink(missing_ok=True)
            path, reused = twin.path, True
        elif prepared.known:
            path, reused = prepared.known, True
        else:
            path, reused = place(prepared), False
            result.gaps.update(prepared.gaps)
        filed = Filed(source_id=key, kind=media.kind, sha256=prepared.sha256, path=path,
                      taken=int(prepared.moment.timestamp()), offset_minutes=offset_minutes,
                      latitude=latitude, longitude=longitude, width=prepared.width,
                      height=prepared.height, thumbnail=prepared.thumbnail, reused=reused)  # fmt: skip
        result.filed[key] = filed
        by_sha.setdefault(prepared.sha256, filed)

    try:
        in_parallel(order, prepare, save, workers, stop=stop, ordered=True)
    finally:
        for leftover in staging.glob("*"):  # (a stop part-way leaves staged files nobody will move)
            if leftover.is_file():
                leftover.unlink()
    return result


__all__ = ["PHOTOS", "PLATFORM_NAMES", "VIDEOS", "Filed", "Filing", "album_folders", "file_export",
           "local", "offset", "platform_folder", "positions", "stem"]
