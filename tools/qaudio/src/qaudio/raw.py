"""What the tags of a file say, under the tags' own names.

Each value stands under its name in one of three families: `id3` (`TIT2`, `TXXX:ARTISTS`), `mp4` (`©nam`,
`----:ARTISTS`) and `named` (`ARTISTS`), which has Vorbis comments, WMA, the few fields of WAV and AIFF, and
whatever FFmpeg finds. Only tags that are known here are taken from ID3 and MP4: the buyer's name and account
in bought files (`apID`, `ownr`, `TOWN` …) are never read.
"""

from __future__ import annotations

import base64
import re
import struct
import unicodedata
import zlib
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any, Callable

from tinytag import TinyTag

from qaudio import ffmpeg
from qaudio.sound import BROKEN, MOST, Sound, _atoms, _seven

SIGNS = re.compile(r"[\W_]+")
Pairs = list[tuple[str, str]]


def plain(name: str) -> str:
    """The name of a free tag as it is compared: without capitals, spaces and signs."""
    start, colon, free = name.partition(":")
    return start + colon + SIGNS.sub("", free).lower() if colon else name


@dataclass
class Raw:
    family: str = "named"
    values: dict[str, list[str]] = field(default_factory=dict)  # by the tag's name as compared
    names: dict[str, str] = field(default_factory=dict)  # and as it is written
    pairs: dict[str, Pairs] = field(default_factory=dict)  # who did what: (role, name)
    old: dict[str, str] = field(default_factory=dict)  # of an ID3v1 tag, by the names of ID3v2
    pictures: list[tuple[int, bytes]] = field(
        default_factory=list
    )  # (what it shows, as ID3 numbers it; the picture)

    def add(self, name: str, *said: str) -> None:
        key = plain(name) if self.family != "named" else SIGNS.sub("", name).lower()
        kept = [one for one in (clean(text) for text in said) if one]
        if kept:
            self.names.setdefault(key, name)
            self.values.setdefault(key, []).extend(kept)

    @property
    def cover(self) -> bytes | None:
        """The front of the album; without one, the first picture."""
        front = [data for kind, data in self.pictures if kind == 3]
        rest = [
            data for kind, data in self.pictures if kind not in (1, 2)
        ]  # (not a program's icon)
        return (front or rest or [None])[0]  # type: ignore[list-item]


def clean(text: str) -> str:
    """Without what cannot be seen, and nothing around it."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(
        one for one in text if one in "\n\t" or unicodedata.category(one) not in ("Cc", "Cs", "Co")
    )
    return unicodedata.normalize("NFC", text).strip().strip("\ufeff").strip()


def eight_bits(data: bytes) -> str:
    """Text whose tag says Latin-1, and which often is UTF-8 or Windows' own."""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace") if not _odd(data) else data.decode("latin-1")


def _odd(data: bytes) -> bool:
    return any(one in data for one in b"\x81\x8d\x8f\x90\x9d")


def read(path: Path, sound: Sound) -> Raw:
    """Every tag of a file that qaudio has a use for."""
    kinds = {kind for kind, _data in sound.tags}
    if "ilst" in kinds:
        raw = Raw("mp4")
    elif "vorbis" in kinds or not kinds & {"id3", "id3v1"}:
        raw = Raw("named")
    else:
        raw = Raw("id3")
    for kind, data in sound.tags:
        if kind == "ilst":
            _safely(_mp4, raw, data)
        elif kind == "vorbis":
            _safely(_vorbis, raw, data)
        elif kind == "picture":
            _safely(_flac_picture, raw, data)
        elif kind == "id3" and raw.family == "id3":
            _safely(_id3, raw, data)
        elif kind == "id3v1":
            _id3v1(raw, data)
    if sound.container in ("asf", "wav", "aiff") and raw.family == "named":
        _by_tinytag(raw, path)
    elif sound.container == "other" and not raw.values and (probed := ffmpeg.probe(path)):
        for name, value in probed.tags.items():
            raw.add(name, value)
    return raw


def _safely(reader: Callable[[Raw, bytes], None], raw: Raw, data: bytes) -> None:
    """What comes before a broken part is kept."""
    try:
        reader(raw, data)
    except (*BROKEN, zlib.error):
        pass


# --- ID3 -------------------------------------------------------------------------------------------------

# The names of ID3v2.2, and those of today.
OLD = {
    b"TT1": "TIT1", b"TT2": "TIT2", b"TT3": "TIT3", b"TP1": "TPE1", b"TP2": "TPE2", b"TP3": "TPE3", b"TP4": "TPE4",
    b"TAL": "TALB", b"TRK": "TRCK", b"TPA": "TPOS", b"TYE": "TYER", b"TDA": "TDAT", b"TOR": "TORY", b"TCO": "TCON",
    b"TCM": "TCOM", b"TXT": "TEXT", b"TLA": "TLAN", b"TRC": "TSRC", b"TBP": "TBPM", b"TPB": "TPUB", b"TCP": "TCMP",
    b"TSP": "TSOP", b"TS2": "TSO2", b"GP1": "GRP1", b"COM": "COMM", b"ULT": "USLT", b"SLT": "SYLT", b"PIC": "APIC",
    b"TXX": "TXXX", b"UFI": "UFID", b"POP": "POPM", b"IPL": "IPLS",
}  # fmt: skip
TEXTS = {name for name in OLD.values() if name[0] in "TG"} - {"TXXX"} | {
    "TDRC", "TDRL", "TDOR", "TDES", "TRSN", "XSOP",
}  # fmt: skip
CODES = {0: "latin-1", 1: "utf-16", 2: "utf-16-be", 3: "utf-8"}


def _texts(code: int, data: bytes) -> list[str]:
    """The texts in a frame, divided by zeros."""
    if code == 0:
        return [eight_bits(one) for one in data.split(b"\0")]
    if code == 3:
        return data.decode("utf-8", "replace").split("\0")
    if code not in CODES:
        return [eight_bits(bytes([code]) + data)]
    data = data[: len(data) // 2 * 2]
    order = "utf-16-be" if code == 2 or data[:2] == b"\xfe\xff" else "utf-16-le"
    return [one.lstrip("\ufeff") for one in data.decode(order, "replace").split("\0")]


def _cut(code: int, data: bytes) -> tuple[bytes, bytes]:
    """Up to the zero that ends a text, and what is behind it."""
    if code in (1, 2):
        for at in range(0, len(data) - 1, 2):
            if data[at : at + 2] == b"\0\0":
                return data[:at], data[at + 2 :]
        return data, b""
    first, _zero, rest = data.partition(b"\0")
    return first, rest


def _id3(raw: Raw, data: bytes) -> None:
    version, flags = data[3], data[5]
    body = data[10:]
    if version < 4 and flags & 0x80:
        body = body.replace(b"\xff\0", b"\xff")
    at = 0
    if version >= 3 and flags & 0x40:
        at = struct.unpack(">I", body[:4])[0] + 4 if version == 3 else _seven(body[:4])
    head = 6 if version == 2 else 10
    while at + head <= len(body) and body[at] != 0:
        if version == 2:
            name, size, second = (
                OLD.get(body[at : at + 3], ""),
                int.from_bytes(body[at + 3 : at + 6], "big"),
                0,
            )
        else:
            name = body[at : at + 4].decode("latin-1")
            size, second = _size(body, at, version), body[at + 9]
        content = body[at + head : at + head + size]
        at += head + size
        try:
            content = _opened(content, version, second)
            _frame(raw, name, content)
        except (*BROKEN, zlib.error):
            continue  # one frame that is broken


def _size(body: bytes, at: int, version: int) -> int:
    """The size of a frame. Some programs wrote ID3v2.4 with the sizes of 2.3."""
    whole = int.from_bytes(body[at + 4 : at + 8], "big")
    if version == 3 or whole < 0x80:
        return whole
    seven = _seven(body[at + 4 : at + 8])

    def fits(size: int) -> bool:
        after = body[at + 10 + size : at + 14 + size]
        return (
            at + 10 + size == len(body)
            or after[:1] == b"\0"
            or bool(re.fullmatch(rb"[A-Z][A-Z0-9]{3}", after))
        )

    return whole if not fits(seven) and fits(whole) else seven


def _opened(content: bytes, version: int, flags: int) -> bytes:
    if version == 4:
        if flags & 0x40:
            content = content[1:]
        if flags & 0x04:
            raise ValueError("encrypted")
        if flags & 0x01:
            content = content[4:]
        if flags & 0x02:
            content = content.replace(b"\xff\0", b"\xff")
        if flags & 0x08:
            content = zlib.decompress(content)
    elif version == 3 and flags:
        if flags & 0x40:
            raise ValueError("encrypted")
        if flags & 0x80:
            content = content[4:]
        if flags & 0x20:
            content = content[1:]
        if flags & 0x80:
            content = zlib.decompress(content)
    return content


def _frame(raw: Raw, name: str, content: bytes) -> None:
    if not content:
        return
    code, rest = content[0], content[1:]
    if name in TEXTS:
        raw.add(name, *(_genres(_texts(code, rest)) if name == "TCON" else _texts(code, rest)))
    elif name == "TXXX":
        first, rest = _cut(code, rest)
        raw.add("TXXX:" + clean(_texts(code, first)[0]), *_texts(code, rest))
    elif name in ("COMM", "USLT"):
        first, text = _cut(code, rest[3:])
        about = clean(_texts(code, first)[0])
        if name == "COMM" and about.startswith(("iTun", "Songs-DB", "MusicMatch")):
            return  # what programs keep for themselves
        said = "\n".join(one for one in _texts(code, text) if one)
        if about and name in raw.values:
            return
        if not about and raw.names.get(name) == f"{name} ":  # one without a name is better
            del raw.values[name]
        if name not in raw.values:
            raw.names[name] = name if not about else f"{name} "
            raw.add(name, said)
    elif name == "SYLT" and rest[3] == 2 and rest[4] in (0, 1):
        raw.add("SYLT", _timed(code, _cut(code, rest[5:])[1]))
    elif name in ("TIPL", "TMCL", "IPLS"):
        both = [clean(one) for one in _texts(code, rest)]
        found = [(role, who) for role, who in zip(both[::2], both[1::2]) if who]
        if found:
            raw.names[name] = name
            raw.pairs.setdefault(name, []).extend(found)
    elif name == "UFID":
        owner, _zero, number = content.partition(b"\0")
        if owner == b"http://musicbrainz.org":
            raw.add("UFID", number.decode("latin-1"))
    elif name == "POPM":
        _who, _zero, rest = content.partition(b"\0")  # (whose stars they are is not kept)
        if rest and rest[0]:
            raw.add("POPM", str(rest[0]))
    elif name == "APIC":
        _picture(raw, code, rest)


def _picture(raw: Raw, code: int, rest: bytes) -> None:
    if rest[:3] in (b"JPG", b"PNG"):  # as ID3v2.2 has it
        kind, rest = rest[3], rest[4:]
    else:
        form, _zero, rest = rest.partition(b"\0")
        if form == b"-->":
            return  # only a link
        kind, rest = rest[0], rest[1:]
    data = _cut(code, rest)[1]
    if data:
        raw.pictures.append((kind, data))


def _timed(code: int, data: bytes) -> str:
    """Lyrics that say when each line is sung, as `[01:23.45]line`."""
    lines: list[tuple[int, str]] = []
    while data:
        first, rest = _cut(code, data)
        if len(rest) < 4:
            break
        text, when = _texts(code, first)[0], struct.unpack(">I", rest[:4])[0]
        data = rest[4:]
        if lines and text and not text.startswith(("\n", "\r")):  # a syllable of the same line
            lines[-1] = lines[-1][0], lines[-1][1] + text
        else:
            lines.append((when, text.strip("\r\n")))
    if len(lines) == 1 and "\n" not in lines[0][1]:
        return lines[0][1]
    return "\n".join(
        f"[{when // 60000:02}:{when % 60000 / 1000:05.2f}]{text.strip()}" for when, text in lines
    )


@lru_cache
def genres() -> list[str]:
    """The genres that ID3v1 and MP4 have as numbers."""
    return (resources.files("qaudio") / "data" / "genres.txt").read_text("utf-8").splitlines()


def _genres(said: list[str]) -> list[str]:
    """`17`, `(17)`, `(17)(4)Eurodisco` as words."""
    found: list[str] = []
    for text in said:
        text = clean(text)
        while mark := re.match(r"\((\d{1,3}|RX|CR)\)", text):
            found.append(_genre(mark[1]))
            text = text[mark.end() :]
        text = text[1:] if text.startswith("((") else text
        if text:
            found.append(_genre(text))
    return list(dict.fromkeys(one for one in found if one))


def _genre(text: str) -> str:
    if text.isdecimal() and len(text) < 4:
        return genres()[int(text)] if int(text) < len(genres()) else ""
    return {"RX": "Remix", "CR": "Cover"}.get(text, text)


def _id3v1(raw: Raw, data: bytes) -> None:
    """The oldest tag, of 128 bytes: asked last, because it cuts off what is longer than 30 letters."""

    def text(start: int, end: int) -> str:
        return clean(eight_bits(data[start:end].split(b"\0")[0]))

    raw.old = {
        "TIT2": text(3, 33),
        "TPE1": text(33, 63),
        "TALB": text(63, 93),
        "TYER": text(93, 97),
        "COMM": text(97, 127),
    }
    if data[125] == 0 and data[126]:
        raw.old["TRCK"] = str(data[126])
    raw.old["TCON"] = _genre(str(data[127]))
    raw.old = {name: value for name, value in raw.old.items() if value}


# --- MP4 -------------------------------------------------------------------------------------------------

ATOMS = {
    "©nam", "©ART", "aART", "©alb", "©wrt", "©com", "©grp", "©cmt", "©day", "©gen", "gnre", "©lyr", "©pub", "©con",
    "©dir", "©des", "desc", "ldes", "trkn", "disk", "cpil", "tmpo", "tvsh", "tvnn", "purd", "soar", "soaa", "covr",
}  # fmt: skip


def _mp4(raw: Raw, data: bytes) -> None:
    for atom, first, last in _atoms(data):
        name = atom.decode("latin-1")
        said: list[tuple[int, bytes]] = []
        for part, begin, end in _atoms(data, first, last):
            content = data[begin:end]
            if part == b"data":
                said.append((int.from_bytes(content[:4], "big") & 0xFFFFFF, content[8:]))
            elif part == b"name" and name == "----":
                name = "----:" + content[4:].decode("utf-8", "replace")
        if name.startswith("----:"):
            raw.add(name, *(_mp4_text(kind, value) for kind, value in said if kind in (0, 1, 2)))
        elif name == "covr":
            raw.pictures += [(3, value) for _kind, value in said if value]
        elif name in ("trkn", "disk"):
            for _kind, value in said[:1]:
                one, of = struct.unpack(">HH", value[2:6])
                raw.add(name, f"{one}/{of}")
        elif name == "gnre":
            raw.add(name, *(_genre(str(int.from_bytes(value, "big") - 1)) for _kind, value in said))
        elif name in ("cpil", "tmpo"):
            raw.add(name, *(str(int.from_bytes(value, "big")) for _kind, value in said if value))
        elif name in ATOMS:
            raw.add(name, *(_mp4_text(kind, value) for kind, value in said))


def _mp4_text(kind: int, value: bytes) -> str:
    return value.decode("utf-16-be", "replace") if kind == 2 else eight_bits(value)


# --- Vorbis comments, and the rest -----------------------------------------------------------------------


def _vorbis(raw: Raw, data: bytes) -> None:
    at = 4 + struct.unpack_from("<I", data)[0]
    count = struct.unpack_from("<I", data, at)[0]
    at += 4
    for _one in range(count):
        size = struct.unpack_from("<I", data, at)[0]
        said = data[at + 4 : at + 4 + size]
        at += 4 + size
        name, equals, value = said.partition(b"=")
        if not equals or at > len(data):
            continue
        key = name.decode("latin-1").upper()
        if key == "METADATA_BLOCK_PICTURE":
            _safely(_flac_picture, raw, base64.b64decode(value))
        elif key == "COVERART":
            raw.pictures.append((0, base64.b64decode(value)))
        else:
            raw.add(key, value.decode("utf-8", "replace"))


def _flac_picture(raw: Raw, data: bytes) -> None:
    kind, length = struct.unpack_from(">II", data)
    form, at = data[8 : 8 + length], 8 + length
    at += 4 + struct.unpack_from(">I", data, at)[0] + 16
    size = struct.unpack_from(">I", data, at)[0]
    if form != b"-->" and data[at + 4 : at + 4 + size]:
        raw.pictures.append((kind, data[at + 4 : at + 4 + size]))


# What tinytag calls things, where a Vorbis comment calls them otherwise.
SAME = {
    "track": "TRACKNUMBER", "track_total": "TRACKTOTAL", "disc": "DISCNUMBER", "disc_total": "DISCTOTAL", "year": "DATE",
}  # fmt: skip


def _by_tinytag(raw: Raw, path: Path) -> None:
    """The fields of WMA, WAV and AIFF."""
    if path.stat().st_size > MOST * 8:
        return
    try:
        with open(path, "rb") as file:
            said: Any = TinyTag.get(file_obj=file, duration=False, image=True)
    except BROKEN:
        return
    for name, values in said.as_dict().items():
        if name in ("filename", "filesize", "mime_type", "is_lossless") or not isinstance(
            values, list
        ):
            continue
        raw.add(SAME.get(name, name.upper()), *(str(one) for one in values))
    for kind, pictures in said.images.as_dict().items():
        raw.pictures += [(3 if kind == "front_cover" else 0, one.data) for one in pictures]
