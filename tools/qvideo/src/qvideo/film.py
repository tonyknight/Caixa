"""What is inside a file: its picture and sound, which browsers play it, and the fingerprint it is known by (Rules, sections 3 and 10)."""

from __future__ import annotations

import hashlib
import json
import struct
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any, BinaryIO, Iterator, Sequence

from qvideo import ffmpeg
from qvideo.errors import QvideoError

CHUNK = 1 << 20

# Endings of videos. A file that has another is looked at when it begins as a video does.
VIDEO = frozenset(
    "mp4 m4v mov qt 3gp 3g2 mkv webm avi divx mpg mpeg mpe m2v vob ts mts m2ts tod mod dv dif wmv asf flv f4v ogv ogm mxf rm rmvb".split()
)
# Of these there are more files of another kind, such as programs: only what begins as a video counts.
OTHERS_TOO = frozenset("ts mts mod tod dif rm".split())
BEGINNINGS = (b"\x1a\x45\xdf\xa3", b"\x00\x00\x01\xba", b"\x30\x26\xb2\x75\x8e\x66\xcf\x11", b"FLV\x01", b"OggS")  # fmt: skip
PICTURES = (
    b"hei",
    b"hev",
    b"mif",
    b"msf",
    b"avi",
    b"crx",
    b"jp2",
    b"jpx",
    b"M4A",
    b"M4B",
    b"F4A",
)  # what stands after `ftyp` when it is a picture or a sound
LOCKED = frozenset(("drmi", "drms", "encv", "enca", "drmt", "p608"))
# What a WMV says that is protected: the marks of its Content Encryption Objects.
LOCKS = (bytes.fromhex("fbb3112223bdd211b4b700a0c955fc6e"), bytes.fromhex("14e68a292226174cb935dae07ee9289c"))  # fmt: skip


class Unreadable(QvideoError):
    """It says that it is a video, and cannot be read as one."""


@dataclass
class Film:
    container: str
    picture: str
    sound: str | None
    plays: str  # yes, some, no
    seconds: float
    width: int  # as it is shown
    height: int
    frame_rate: float | None = None
    bit_rate: int | None = None
    parts: list[tuple[int, int]] = field(
        default_factory=list
    )  # where its media data is; none: all of the file
    locked: bool = False
    tags: dict[str, str] = field(
        default_factory=dict
    )  # as FFmpeg names them: what is written in it, without exiftool


def media(path: Path) -> str | None:
    """What a browser calls a video, by its first bytes; None when it is none, by those or by its name."""
    if path.suffix[1:].lower() not in VIDEO:
        return None
    with open(path, "rb") as file:
        head = file.read(1 << 10)
    if head[4:8] == b"ftyp":
        if not _begins_as_a_video(head):
            return None
        return "video/quicktime" if head[8:12] == b"qt  " else "video/mp4"
    if _is_boxed(head):
        return "video/quicktime"
    if head.startswith(BEGINNINGS[0]):
        return "video/webm" if b"webm" in head[:64] else "video/x-matroska"
    if head.startswith(b"OggS"):
        return "video/ogg"
    return "application/octet-stream" if _begins_as_a_video(head) or _is_another(head) else None


def _is_another(head: bytes) -> bool:
    """The first bytes of kinds that no browser plays, and that nobody but a program for videos opens: MPEG, DV, MXF, RealMedia."""
    return head.startswith((b"\x00\x00\x01\xb3", b"\x1f\x07\x00", b"\x06\x0e\x2b\x34", b".RMF"))


def look(path: Path) -> Film | None:
    """What is inside a file; None when it is no video. Raises `Unreadable` when it is called one and is none that can be read."""
    ending = path.suffix[1:].lower()
    named = ending in VIDEO
    with open(path, "rb") as file:
        head = file.read(1 << 16)
        if (not named or ending in OTHERS_TOO) and not _begins_as_a_video(head):
            return None
        boxed = _is_boxed(head)
        parts, missing = _media(file) if boxed else ([], 0.0)
    said = _probe(path)
    streams = said.get("streams", [])
    picture = next((one for one in streams if _is_picture(one)), None)
    sound = next((one for one in streams if one.get("codec_type") == "audio"), None)
    if picture is None:
        if named:
            why = said.get("wrong") or "there is no picture in it"
            raise Unreadable(f"cannot be read: {why}")
        return None
    locked = any(one.get("codec_tag_string") in LOCKED for one in streams) or (
        head.startswith(BEGINNINGS[2]) and any(lock in head for lock in LOCKS)
    )
    width, height = _size(picture)
    if not locked and (missing > 0.1 or not width or not height):
        why = "it breaks off before its end" if missing > 0.1 else "it has no size"
        raise Unreadable(f"cannot be read: {why}")
    whole = said.get("format", {})
    container = _container(str(whole.get("format_name", "")), head)
    kind = str(picture.get("codec_name") or "unknown")
    heard = str(sound.get("codec_name") or "unknown") if sound else None
    return Film(
        container, kind, heard, plays(container, kind, str(picture.get("pix_fmt") or ""), heard),
        _number(whole.get("duration"), picture.get("duration")) or 0.0, width, height, _rate(picture),
        round(_number(whole.get("bit_rate")) or 0) or None, parts, locked, _tags(whole, picture),
    )  # fmt: skip


def plays(container: str, picture: str, pixels: str, sound: str | None) -> str:
    """In which browsers it can be watched (Rules, section 10): `yes`, `some` or `no`."""
    boxed, web = container in ("mp4", "mov"), container == "webm"
    if picture not in ("h264", "hevc", "vp8", "vp9", "av1") or not (boxed or web or container == "matroska"):  # fmt: skip
        return "no"
    usual = {"h264": container != "webm" and boxed, "vp8": web, "vp9": web or container == "mp4", "av1": web or container == "mp4"}  # fmt: skip
    if not usual.get(picture) or (picture == "h264" and pixels not in ("yuv420p", "yuvj420p", "")):
        return "some"
    return "yes" if sound in ((None, "vorbis", "opus") if web else (None, "aac", "mp3", "opus")) else "some"  # fmt: skip


# --- Asking FFmpeg ---------------------------------------------------------------------------------


def _probe(path: Path) -> dict[str, Any]:
    ran = ffmpeg.run(
        "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,codec_tag_string,width,height,pix_fmt,sample_aspect_ratio,avg_frame_rate,r_frame_rate,duration"
        ":stream_disposition=attached_pic,timed_thumbnails:stream_side_data=rotation:stream_tags=title,artist,date,genre"
        ":format=format_name,duration,bit_rate:format_tags=title,artist,date,genre",
        "-of", "json", f"file:{path}", name="ffprobe",
    )  # fmt: skip
    try:
        said: dict[str, Any] = json.loads(ran.stdout or b"{}")
    except ValueError:
        said = {}
    if not said.get("streams"):
        said["wrong"] = ffmpeg.wrong(ran).removeprefix(f"file:{path}: ")
    return said


def _is_picture(stream: dict[str, Any]) -> bool:
    how = stream.get("disposition", {})
    return stream.get("codec_type") == "video" and not how.get("attached_pic") and not how.get("timed_thumbnails")  # fmt: skip


def _number(*values: object) -> float | None:
    for one in values:
        try:
            number = float(str(one))
        except ValueError:
            continue
        if 0 < number < float("inf"):
            return number
    return None


def _ratio(value: object) -> Fraction | None:
    first, _, second = str(value or "").replace(":", "/").partition("/")
    if not (first.isdigit() and second.isdigit() and int(first) and int(second)):
        return None
    return Fraction(int(first), int(second))


def _rate(picture: dict[str, Any]) -> float | None:
    rate = _ratio(picture.get("avg_frame_rate")) or _ratio(picture.get("r_frame_rate"))
    return round(float(rate), 3) if rate else None


def _size(picture: dict[str, Any]) -> tuple[int, int]:
    """Width and height as it is shown: with points that are not square drawn out, and upright when it was held so."""
    width, height = int(picture.get("width") or 0), int(picture.get("height") or 0)
    shape = _ratio(picture.get("sample_aspect_ratio"))
    if shape:
        width = round(width * shape)
    turned = next(
        (one["rotation"] for one in picture.get("side_data_list", []) if "rotation" in one), 0
    )
    return (height, width) if round(float(turned)) % 180 == 90 else (width, height)


def _container(name: str, head: bytes) -> str:
    if name.startswith("mov,"):
        return "mov" if head[4:8] != b"ftyp" or head[8:12] == b"qt  " else "mp4"
    if name.startswith("matroska"):
        return "webm" if b"webm" in head[:64] else "matroska"
    return name.partition(",")[0] or "unknown"


def _tags(*places: dict[str, Any]) -> dict[str, str]:
    found: dict[str, str] = {}
    for place in places:
        for name, value in place.get("tags", {}).items():
            found.setdefault(name.lower(), str(value).strip())
    return found


# --- The file itself -------------------------------------------------------------------------------


def _begins_as_a_video(head: bytes) -> bool:
    if head[4:8] == b"ftyp":
        return not head[8:12].startswith(PICTURES)
    if any(
        head[at : at + 1] == b"G"
        and head[at + step : at + step + 1] == b"G"
        and head[at + 2 * step : at + 2 * step + 1] == b"G"
        for at, step in ((0, 188), (4, 192))
    ):
        return True  # (what is sent through the air, and what camcorders make of it)
    return head.startswith(BEGINNINGS) or (head[:4] == b"RIFF" and head[8:12] == b"AVI ")


def _is_boxed(head: bytes) -> bool:
    return head[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip", b"pnot")


def _media(file: BinaryIO) -> tuple[list[tuple[int, int]], float]:
    """Where the media data of an MP4 or MOV is, and how much of it is missing, as a part of all."""
    end = file.seek(0, 2)
    found: list[tuple[int, int]] = []
    at, wanted = 0, 0
    while at + 8 <= end:
        file.seek(at)
        head = file.read(16)
        size, kind = struct.unpack(">I4s", head[:8])
        before = 8
        if size == 1 and len(head) == 16:
            size, before = struct.unpack(">Q", head[8:])[0], 16
        elif size == 0:
            size = end - at  # (it goes to the end)
        if size < before:
            break
        if kind == b"mdat" and size > before:
            wanted += size - before
            if at + before < end:
                found.append((at + before, min(size, end - at) - before))
        at += size
    there = sum(size for _start, size in found)
    return found, 1 - there / wanted if wanted else 0.0


def prints(path: Path, parts: Sequence[tuple[int, int]]) -> tuple[str, str]:
    """The SHA-256 of a file, and that of its film, read once."""
    whole = hashlib.sha256()
    if not parts:
        for data in _read(path):
            whole.update(data)
        return whole.hexdigest(), whole.hexdigest()
    film = hashlib.sha256()
    waiting = iter(parts)
    start, size = next(waiting)
    at = 0
    for data in _read(path):
        whole.update(data)
        view, end = memoryview(data), at + len(data)
        while size:
            first, last = max(start, at), min(start + size, end)
            if first < last:
                film.update(view[first - at : last - at])
            if start + size > end:
                break
            start, size = next(waiting, (0, 0))
        at = end
    return whole.hexdigest(), film.hexdigest()


def _read(path: Path) -> Iterator[bytes]:
    with open(path, "rb") as file:
        while data := file.read(CHUNK):
            yield data
