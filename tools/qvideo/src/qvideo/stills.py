"""The pictures of each video: a still, and a strip of ten small ones (Rules, section 11)."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Sequence

from PIL import Image, ImageOps, ImageStat

from qvideo import ffmpeg
from qvideo.afterwards import Report, go_through
from qvideo.database import now
from qvideo.files import write_bytes
from qvideo.parallel import Gone, Workers
from qvideo.reading import Cancelled, Progress, never
from qvideo.source import PICTURES, ending
from qvideo.vault import MARK, Vault

SMALL, LARGE, TINY = 480, 1280, 160  # pixels on the longer side
QUALITY = {"s": 78, "l": 82, "strip": 70}
MANY = 10  # pictures in a strip
SHORT = 2.0  # seconds: a video that is shorter has no strip
LATEST = 60.0  # seconds: the still is not from later
APART = 10.0  # seconds: from as far in, or as far apart, the nearest picture that stands by itself will do (which is fast)
AT_ONCE = MANY * 1920 * 1080  # pixels of videos that one run of FFmpeg has open
LONGEST = 180  # seconds to wait for it
BROWSERS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}  # what every one of them shows
EVEN = 7.0  # by how much a picture of a single colour may vary


Pictures = list[Image.Image | None]


@dataclass(frozen=True)
class Wanted:
    """A video that has no pictures yet."""

    number: int
    path: Path
    mark: str
    seconds: float
    width: int
    height: int
    beside: tuple[Path, ...]  # pictures that lie beside it


@dataclass(frozen=True)
class Made:
    still: str | None = None  # "video", or the name of the picture beside it
    strip: int = 0


# --- on a worker ----------------------------------------------------------------------------------------


def make(one: Wanted, folder: Path) -> Made:
    """Make the pictures of a video, as far as there can be any."""
    source, still = None, None
    for path in one.beside:
        if (still := _picture(path)) is not None:
            source = path.name
            break
    where = [one.seconds * (0.05 + 0.1 * k) for k in range(MANY)] if one.seconds > 0 else []
    with tempfile.TemporaryDirectory(prefix="qvideo-") as made:
        room = Path(made) / "taken.ppm"
        first = [min(one.seconds / 10, LATEST)] if still is None else []
        large, small = _take(one, room, first, where)
        if still is None:
            still = large[0]
            better = [k for k, tiny in enumerate(small) if tiny is not None and not is_even(tiny)]
            if better and (still is None or is_even(still)):
                still = _take(one, room, [where[better[0]]], [])[0][0] or still
            if still is None:  # (only its beginning can be read)
                still = _take(one, room, [0.0], [])[0][0]
            source = "video" if still is not None else None
    if still is None:
        return Made()
    _keep(still, LARGE, folder / f"{one.mark}-l.jpg", "l")
    _keep(still, SMALL, folder / f"{one.mark}-s.jpg", "s")
    strip = [tiny for tiny in small if tiny is not None]
    if one.seconds < SHORT or len(strip) < MANY:
        return Made(source)
    width, height = strip[0].size
    whole = Image.new("RGB", (width * MANY, height))
    for k, tiny in enumerate(strip):
        whole.paste(tiny, (k * width, 0))
    _keep(whole, whole.width, folder / f"{one.mark}-strip.jpg", "strip")
    return Made(source, MANY)


def is_even(picture: Image.Image) -> bool:
    """Whether it is black, white, or all of one colour."""
    small = picture.convert("RGB").resize((32, 18), Image.Resampling.BOX)
    return max(ImageStat.Stat(small).stddev) < EVEN


def _picture(path: Path) -> Image.Image | None:
    """A picture that lies beside a video, upright."""
    try:
        with Image.open(path) as image:
            image.draft("RGB", (LARGE * 2, LARGE * 2))
            image.load()
            return ImageOps.exif_transpose(image).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        return None


def given(content: bytes) -> tuple[bytes, str] | None:
    """A picture that a person gives, and the ending of its file: as it is when every browser shows it, else as a JPEG.
    None: it cannot be read as one."""
    try:
        with Image.open(BytesIO(content)) as image:
            image.load()  # (all of it: a file may be cut off)
            if kind := BROWSERS.get(image.format or ""):
                return content, kind
            plain = ImageOps.exif_transpose(image).convert("RGBA")
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        return None
    white = Image.new("RGBA", plain.size, (255, 255, 255, 255))
    out = BytesIO()
    Image.alpha_composite(white, plain).convert("RGB").save(out, "JPEG", quality=92)
    return out.getvalue(), ".jpg"


def of_file(path: Path, folder: Path) -> str | None:
    """Make both sizes of a picture that is a file of its own; its name among the pictures, or None when it cannot be read."""
    mark = hashlib.sha256(path.read_bytes()).hexdigest()[:MARK]
    picture = _picture(path)
    if picture is None:
        return None
    _keep(picture, LARGE, folder / f"{mark}-l.jpg", "l")
    _keep(picture, SMALL, folder / f"{mark}-s.jpg", "s")
    return mark


def _keep(picture: Image.Image, longest: int, path: Path, kind: str) -> None:
    if max(picture.size) > longest:
        picture = ImageOps.contain(picture, (longest, longest), Image.Resampling.LANCZOS)
    out = BytesIO()
    picture.save(out, "JPEG", quality=QUALITY[kind], optimize=True, progressive=kind == "l")
    write_bytes(path, out.getvalue())


def _take(
    one: Wanted, room: Path, large: Sequence[float], small: Sequence[float]
) -> tuple[Pictures, Pictures]:
    """Pictures from several moments of a video, large and small; None where there is none."""
    big, tiny = _run(one, room, large, small, [at >= APART for at in large])
    apart = small[1] - small[0] if len(small) > 1 else APART
    if apart < APART and any(is_same(*two) for two in zip(tiny, tiny[1:])):
        # few of its pictures stand by themselves: the others have to be worked out from them
        tiny = _run(one, room, [], small, [], near=False)[1]
    return big, tiny


def is_same(one: Image.Image | None, other: Image.Image | None) -> bool:
    return one is None or (other is not None and one.tobytes() == other.tobytes())


def _run(
    one: Wanted,
    room: Path,
    large: Sequence[float],
    small: Sequence[float],
    near_large: Sequence[bool],
    near: bool = True,
) -> tuple[Pictures, Pictures]:
    """Have FFmpeg take them, all in one run, but for so large ones that it would hold too much."""
    each = max(1, AT_ONCE // max(1, one.width * one.height))
    found: Pictures = []
    for at, loose in zip(large, near_large):
        found += _together(one, room, [at], loose, _fitting(one, LARGE))
    tiny: Pictures = []
    for start in range(0, len(small), each):
        some = small[start : start + each]
        taken = _together(one, room, some, near, _fitting(one, TINY))
        if None in taken and len(some) > 1:  # one that is missing takes the others with it
            taken = [_together(one, room, [at], near, _fitting(one, TINY))[0] for at in some]
        tiny += taken
    return found, tiny


def _fitting(one: Wanted, longest: int) -> tuple[int, int]:
    by = min(1.0, longest / max(one.width, one.height, 1))
    return max(2, round(one.width * by)), max(2, round(one.height * by))


def _together(
    one: Wanted, room: Path, moments: Sequence[float], near: bool, size: tuple[int, int]
) -> Pictures:
    """Pictures of one size from some moments. `near`: the nearest before each that stands by itself will do."""
    words, chain = ["-v", "error", "-nostdin", "-y"], ""
    for k, at in enumerate(moments):
        words += ["-threads", "1", *(["-noaccurate_seek"] if near else []), "-ss", f"{at:.3f}", "-an", "-sn", "-dn", "-i", f"file:{one.path}"]  # fmt: skip
        chain += f"[{k}:v:0]trim=end_frame=1,setpts=PTS-STARTPTS,scale={size[0]}:{size[1]}:flags=area,setsar=1,format=rgb24[p{k}];"
    beside = "".join(f"[p{k}]" for k in range(len(moments)))
    chain += f"{beside}hstack=inputs={len(moments)}[all]" if len(moments) > 1 else "[p0]null[all]"
    room.unlink(missing_ok=True)
    words += ["-filter_complex", chain, "-map", "[all]", "-frames:v", "1", "-c:v", "ppm", "-f", "image2", "-update", "1", str(room)]  # fmt: skip
    try:
        ffmpeg.run(*words, longest=LONGEST)
    except subprocess.TimeoutExpired:
        return [None] * len(moments)
    whole = _picture(room) if room.exists() else None
    if whole is None:
        return [None] * len(moments)
    return [whole.crop((k * size[0], 0, (k + 1) * size[0], size[1])) for k in range(len(moments))]


# --- all of them ------------------------------------------------------------------------------------------


def waiting(vault: Vault) -> list[Wanted]:
    """The videos that have no pictures yet."""
    found = []
    for number, path, film, seconds, width, height, beside in vault.database.execute(
        "SELECT video_id, file_path, film_sha256, length_seconds, width, height, beside FROM cx_video"
        " WHERE still_made_at IS NULL AND missing_since IS NULL ORDER BY video_id"
    ):
        pictures = [one for one in json.loads(beside) if ending(one) in PICTURES]
        pictures.sort(key=lambda one: PICTURES.index(ending(one)))
        found.append(
            Wanted(number, vault.root / path, film[:MARK], seconds, width, height, tuple(vault.root / one for one in pictures))
        )  # fmt: skip
    return found


def keep(
    vault: Vault,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Report:
    """Make what is not made. Stopped, the next time goes on with the rest."""
    ffmpeg.needed()
    folder, failed = vault.stills, 0

    def work(pool: Workers, one: Wanted) -> Made | None:
        try:
            return pool.do(make, one, folder)
        except (Gone, OSError):
            return None

    def write(one: Wanted, made: Made | None) -> int:
        nonlocal failed
        made = made or Made()
        failed += made.still is None
        vault.database.execute(
            "UPDATE cx_video SET still = ?, strip_pictures = ?, still_made_at = ? WHERE video_id = ?",
            (made.still, made.strip, now(), one.number),
        )
        return one.number

    report = go_through(vault, waiting(vault), work, write, what="making pictures", workers=workers, progress=progress, cancelled=cancelled)  # fmt: skip
    report.failed = failed
    tidy(vault)
    return report


def tidy(vault: Vault) -> int:
    """Remove the pictures of videos that are not in the vault any more. How many went."""
    ask = vault.database.execute
    known = {mark for (mark,) in ask(f"SELECT substr(film_sha256, 1, {MARK}) FROM cx_video")}
    known |= {mark for (mark,) in ask("SELECT picture FROM cx_portrait WHERE picture IS NOT NULL")}
    gone = [path for path in vault.stills.glob("*.jpg") if path.name.rpartition("-")[0] not in known] if vault.stills.is_dir() else []  # fmt: skip
    for path in gone:
        path.unlink(missing_ok=True)
    return len(gone)
