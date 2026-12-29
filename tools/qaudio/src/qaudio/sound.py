"""What is inside a file: the kind of sound, where its bytes are, and its fingerprint (the Rules, section
3). The file's ending is not asked. Where the tags are is noted on the way, for `raw`."""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO, Iterator

from tinytag import TinyTag, TinyTagException

from qaudio import ffmpeg, mpeg

# What reads the tags, by what stands in the centre of the vault; raised when its files should be read again.
# 2: a show is who it is by, before the album; 3: and its folder is called so
READERS = {"artist": 1, "show": 3}
CHUNK = 1024 * 1024
MOST = 512 * 1024 * 1024  # a table or tag larger than this is none
# What reading a broken file ends in.
BROKEN = (TinyTagException, struct.error, ArithmeticError, LookupError, ValueError)

# Endings of audio files that qaudio cannot look into; FFmpeg may.
OTHERS = frozenset(
    "aa3 ac3 amr ape au caf dff dsf dts eac3 mka mlp mp1 mp2 mpc oma ra rm shn snd spx tak tta voc w64 weba wv".split()
)
AUDIO = OTHERS | frozenset(
    "aac aif aifc aiff flac m4a m4b m4p m4r mp3 oga ogg opus wav wave wma".split()
)
# What every browser plays, in these containers (D12).
PLAYED = {("mp3", "mp3"), ("aac", "mp4"), ("flac", "flac")}
# The signs files begin with, where they stand, and what browsers call such a file.
MEDIA = (
    (b"fLaC", 0, "audio/flac"), (b"ftyp", 4, "audio/mp4"), (b"OggS", 0, "audio/ogg"), (b"WAVE", 8, "audio/wav"),
    (b"AIFF", 8, "audio/aiff"), (b"AIFC", 8, "audio/aiff"), (bytes.fromhex("3026b2758e66cf11"), 0, "audio/x-ms-wma"),
)  # fmt: skip


@dataclass
class Sound:
    kind: str  # 'mp3', 'aac', 'alac', 'flac', 'vorbis', 'opus', 'wav', 'aiff', 'wma' …; 'film'
    container: str  # 'mp3', 'adts', 'mp4', 'flac', 'ogg', 'wav', 'aiff', 'asf', 'other'
    parts: list[tuple[int, int]] = field(
        default_factory=list
    )  # where the sound is: from, how many bytes
    protected: bool = False
    seconds: float = 0.0
    bit_rate: int | None = None
    sample_rate: int | None = None
    bit_depth: int | None = None
    channels: int | None = None
    tags: list[tuple[str, bytes]] = field(
        default_factory=list
    )  # 'id3', 'id3v1', 'ilst', 'vorbis', 'picture'

    @property
    def plays_everywhere(self) -> bool:
        return (self.kind, self.container) in PLAYED

    @property
    def plays_where_it_lies(self) -> bool:
        """Plain WAV plays in every browser too. It is only made smaller when it is taken in."""
        return self.plays_everywhere or (
            self.container == "wav" and self.kind == "wav" and self.bit_depth in (8, 16, 24)
        )


def media(path: Path) -> str | None:
    """What a browser calls a file of sound, by its first bytes; None when it is none."""
    if path.suffix[1:].lower() not in AUDIO:
        return None
    with open(path, "rb") as file:
        size = file.seek(0, 2)
        start = _id3_in_front(file, size, [])
        file.seek(start)
        head = file.read(12)
        for sign, at, name in MEDIA:
            if head[at : at + len(sign)] == sign:
                return name
        file.seek(start)
        data = file.read(mpeg.LOOK)
    at = mpeg.find(data, end=start + len(data) == size)
    first = mpeg.frame(data[at : at + 7]) if at >= 0 else None
    return {"aac": "audio/aac"}.get(first.kind, "audio/mpeg") if first else None


def look(path: Path) -> Sound | None:
    """What is inside; None when it is no sound, or too broken to tell."""
    try:
        return _look(path)
    except BROKEN:
        return None


def _look(path: Path) -> Sound | None:
    ending = path.suffix[1:].lower()
    with open(path, "rb") as file:
        size = file.seek(0, 2)
        tags: list[tuple[str, bytes]] = []
        start = _id3_in_front(file, size, tags)
        file.seek(start)
        head = file.read(64)
        sound: Sound | None = None
        if head[:4] == b"fLaC":
            sound = _flac(file, start, size)
        elif head[4:8] == b"ftyp":
            sound = _mp4(file, size)
        elif head[:4] == b"OggS":
            sound = _ogg(file, start, size)
        elif head[:4] in (b"RIFF", b"RF64", b"BW64") and head[8:12] == b"WAVE":
            sound = _wav(file, start, size)
        elif head[:4] == b"FORM" and head[8:12] in (b"AIFF", b"AIFC"):
            sound = _aiff(file, start, size)
        elif head[:16] == _ASF:
            sound = _asf(file, start, size)
        elif tags or ending in AUDIO:
            sound = _plain(file, start, size, head, ending)
        if sound is None:
            return None
        sound.tags[:0] = tags
        if sound.container not in ("mp3", "adts") and sound.kind != "film" and not sound.protected:
            _properties(sound, file, path)
    return sound


def fingerprint(path: Path, sound: Sound) -> str:
    """The SHA-256 of the bytes that hold the sound, and of nothing around them."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for start, size in sound.parts:
            file.seek(start)
            while size > 0:
                data = file.read(min(CHUNK, size))
                if not data:
                    break  # (a file that was cut off)
                digest.update(data)
                size -= len(data)
    return digest.hexdigest()


def _properties(sound: Sound, file: BinaryIO, path: Path) -> None:
    """Length, rates and channels, from tinytag; for what it does not know, from FFmpeg if it is there."""
    said: Any = None
    if sound.container != "other":
        try:
            file.seek(0)
            said = TinyTag.get(file_obj=file, tags=False)
        except BROKEN:
            said = None
    if said is not None and said.duration:
        sound.seconds = float(said.duration)
        sound.bit_rate = round(said.bitrate * 1000) if said.bitrate else None
        sound.sample_rate, sound.channels = said.samplerate, said.channels
        sound.bit_depth = said.bitdepth if sound.kind in ("flac", "alac", "wav", "aiff") else None
        return
    probed = ffmpeg.probe(path)
    if probed:
        sound.seconds, sound.bit_rate = probed.seconds, probed.bit_rate
        sound.sample_rate, sound.channels, sound.bit_depth = (
            probed.sample_rate,
            probed.channels,
            probed.bit_depth,
        )
        if sound.kind == "other":
            sound.kind = probed.codec


# --- tags around the sound -----------------------------------------------------------------------------


def _seven(data: bytes) -> int:
    """A number that uses seven bits of each byte."""
    number = 0
    for byte in data:
        number = number << 7 | byte & 0x7F
    return number


def _id3_in_front(file: BinaryIO, size: int, tags: list[tuple[str, bytes]]) -> int:
    """After the ID3v2 tags at the beginning, and the zeros behind them."""
    at = 0
    while True:
        file.seek(at)
        head = file.read(10)
        if head[:3] != b"ID3" or len(head) < 10 or head[3] == 0xFF:
            break
        length = _seven(head[6:10])
        if at + 10 + length > size:
            length = max(0, size - at - 10)
        tags.append(("id3", head + file.read(length)))
        at += 10 + length + (10 if head[5] & 0x10 else 0)
    if not at:
        return 0
    file.seek(at)
    while data := file.read(CHUNK):
        rest = data.lstrip(b"\0")
        at += len(data) - len(rest)
        if rest:
            break
    return at


def _tags_behind(file: BinaryIO, start: int, end: int, tags: list[tuple[str, bytes]]) -> int:
    """Before the tags at the end: ID3v1, Lyrics3, APEv2, and an ID3v2 that was put there."""

    def last(count: int) -> bytes:
        file.seek(max(start, end - count))
        return file.read(end - max(start, end - count))

    while True:
        tail = last(355)
        if tail[-128:-125] == b"TAG" and len(tail) >= 128:
            tags.append(("id3v1", tail[-128:]))
            end -= 355 if tail[:4] == b"TAG+" else 128
        elif tail[-9:] == b"LYRICS200" and tail[-15:-9].isdigit():
            end -= 15 + int(tail[-15:-9])
        elif tail[-9:] == b"LYRICSEND":
            place = last(5100 + 20).find(b"LYRICSBEGIN")
            if place < 0:
                return end
            end -= min(5120, end - start) - place
        elif tail[-32:-24] == b"APETAGEX":
            length, flags = struct.unpack("<I4xI", tail[-20:-8])
            end -= length + (32 if flags & 0x80000000 else 0)
        elif tail[-10:-7] == b"3DI":
            end -= _seven(tail[-4:]) + 20
        else:
            return end
        if end <= start:
            return start


def _plain(file: BinaryIO, start: int, size: int, head: bytes, ending: str) -> Sound | None:
    """Sound without a container, or in one that qaudio does not look into."""
    tags: list[tuple[str, bytes]] = []
    end = _tags_behind(file, start, size, tags)
    parts = [(start, end - start)]
    for sign, kind in (
        (b"wvpk", "wavpack"),
        (b"MAC ", "ape"),
        (b"MPCK", "musepack"),
        (b"MP+", "musepack"),
    ):
        if head.startswith(sign):
            return Sound(kind, "other", parts)
    if ending in OTHERS - {"mp1", "mp2"}:
        return Sound("other", "other", [(0, size)]) if size else None
    said = mpeg.measure(file, start, end)
    if said is None:
        return None
    return Sound(
        said.kind, "adts" if said.kind == "aac" else "mp3", parts, seconds=said.seconds, bit_rate=said.bit_rate,
        sample_rate=said.sample_rate, channels=said.channels, tags=tags,
    )  # fmt: skip


# --- MP4 -----------------------------------------------------------------------------------------------

PICTURES = {b"jpeg", b"mjpa", b"mjpb", b"png ", b"text"}  # not a film: the pictures of chapters


def _atoms(data: bytes, at: int = 0, end: int | None = None) -> Iterator[tuple[bytes, int, int]]:
    """The atoms side by side: name, and where what is in it begins and ends."""
    end = len(data) if end is None else end
    while at + 8 <= end:
        size, name = struct.unpack_from(">I4s", data, at)
        head = 8
        if size == 1 and at + 16 <= end:
            size, head = struct.unpack_from(">Q", data, at + 8)[0], 16
        elif size == 0:
            size = end - at
        if size < head or at + size > end:
            return
        yield name, at + head, at + size
        at += size


def _inside(data: bytes, path: str, at: int = 0, end: int | None = None) -> tuple[int, int] | None:
    """Where the atom at a path such as `mdia/minf/stbl` is."""
    for wanted in path.encode("latin-1").split(b"/"):
        for name, first, last in _atoms(data, at, end):
            if name == wanted:
                at, end = first, last
                break
        else:
            return None
    return at, len(data) if end is None else end


def _top(file: BinaryIO, size: int) -> Iterator[tuple[bytes, int, int]]:
    """The atoms of the file itself, without reading them."""
    at = 0
    while at + 8 <= size:
        file.seek(at)
        head = file.read(16)
        length, name = struct.unpack_from(">I4s", head)
        begins = 8
        if length == 1 and len(head) == 16:
            length, begins = struct.unpack_from(">Q", head, 8)[0], 16
        elif length == 0:
            length = size - at
        if length < begins:
            return
        yield name, at + begins, min(at + length, size)
        at += length


def _mp4(file: BinaryIO, size: int) -> Sound | None:
    top = list(_top(file, size))
    moov = next(((first, last) for name, first, last in top if name == b"moov"), None)
    if moov is None or moov[1] - moov[0] > MOST:
        return None
    file.seek(moov[0])
    data = file.read(moov[1] - moov[0])
    found: tuple[Sound, tuple[int, int]] | None = None
    film = False
    for name, first, last in _atoms(data):
        if name != b"trak":
            continue
        handler = _inside(data, "mdia/hdlr", first, last)
        table = _inside(data, "mdia/minf/stbl", first, last)
        entry = _inside(data, "stsd", *table) if table else None
        if not handler or not table or not entry:
            continue
        what, codec = data[handler[0] + 8 : handler[0] + 12], data[entry[0] + 12 : entry[0] + 16]
        if what == b"vide" and codec not in PICTURES:
            film = True
        if what == b"soun" and found is None:
            found = (
                Sound(
                    _mp4_kind(codec, data[entry[0] + 8 : entry[1]]),
                    "mp4",
                    protected=codec in (b"drms", b"enca"),
                ),
                table,
            )
    if found is None or film:
        return Sound("film", "mp4") if film else None
    sound, table = found
    sound.parts = _chunks(data, *table)
    if not sound.parts:  # a file in pieces, made for sending: the sound is what the pieces hold
        sound.parts = [(first, last - first) for name, first, last in top if name == b"mdat"]
    for name, first, last in _atoms(data):
        if name == b"udta" and (meta := _inside(data, "meta", first, last)):
            begins = meta[0] + (0 if data[meta[0] + 4 : meta[0] + 8] == b"hdlr" else 4)
            if ilst := _inside(data, "ilst", begins, meta[1]):
                sound.tags.append(("ilst", data[ilst[0] : ilst[1]]))
    return sound


def _mp4_kind(codec: bytes, entry: bytes) -> str:
    if codec != b"mp4a":
        names = {
            b"alac": "alac",
            b"drms": "aac",
            b"enca": "aac",
            b"fLaC": "flac",
            b"Opus": "opus",
            b".mp3": "mp3",
        }
        return names.get(codec, codec.decode("latin-1").strip().lower())
    at = entry.find(b"esds")
    if at < 0:
        return "aac"
    said = entry[at + 8 :]  # descriptors: a number for each, its size, and what is in it

    def after(place: int) -> int:
        """Behind a descriptor's size, which is one to four bytes."""
        place += 1
        while place < len(said) and said[place] & 0x80:
            place += 1
        return place + 1

    if not said or said[0] != 3:
        return "aac"
    place = after(0) + 3
    if place >= len(said) or said[place] != 4:
        return "aac"
    place = after(place)
    if place < len(said) and said[place] in (0x69, 0x6B):
        return "mp3"
    if place < len(said) and said[place] not in (0x40, 0x66, 0x67, 0x68):
        return f"mp4a {said[place]:02x}"
    place = after(place + 13) if len(said) > place + 13 and said[place + 13] == 5 else len(said)
    if place + 1 < len(said):
        kind = said[place] >> 3
        if kind == 31:
            kind = 32 + ((said[place] & 7) << 3 | said[place + 1] >> 5)
        if kind not in (1, 2, 4, 5, 29):  # not the AAC that browsers play
            return f"aac {kind}"
    return "aac"


def _chunks(data: bytes, first: int, last: int) -> list[tuple[int, int]]:
    """The chunks of a track, in the order of its table; those that follow one another as one."""

    def numbers(name: str, form: str) -> list[Any]:
        where = _inside(data, name, first, last)
        if not where:
            return []
        count = struct.unpack_from(">I", data, where[0] + 4)[0]
        each = struct.calcsize(form)
        count = min(count, (where[1] - where[0] - 8) // each)
        return list(struct.iter_unpack(form, data[where[0] + 8 : where[0] + 8 + count * each]))

    offsets = [one for one, in numbers("stco", ">I") or numbers("co64", ">Q")]
    runs = numbers("stsc", ">III")
    where = _inside(data, "stsz", first, last)
    if not offsets or not runs or not where:
        return []
    same, count = struct.unpack_from(">II", data, where[0] + 4)
    sizes = [] if same else list(struct.unpack_from(f">{count}I", data, where[0] + 12))
    parts: list[tuple[int, int]] = []
    sample = run = 0
    for number, offset in enumerate(offsets, start=1):
        while run + 1 < len(runs) and runs[run + 1][0] <= number:
            run += 1
        many = min(runs[run][1], count - sample)
        size = same * many if same else sum(sizes[sample : sample + many])
        sample += many
        if parts and sum(parts[-1]) == offset:
            parts[-1] = (parts[-1][0], parts[-1][1] + size)
        elif size:
            parts.append((offset, size))
    return parts


# --- FLAC and Ogg ----------------------------------------------------------------------------------------


def _flac(file: BinaryIO, start: int, size: int) -> Sound | None:
    sound = Sound("flac", "flac")
    at, last = start + 4, False
    while not last:
        file.seek(at)
        head = file.read(4)
        if len(head) < 4:
            return None
        last, kind, length = bool(head[0] & 0x80), head[0] & 0x7F, int.from_bytes(head[1:], "big")
        if kind in (4, 6):
            sound.tags.append(("vorbis" if kind == 4 else "picture", file.read(length)))
        at += 4 + length
    end = _tags_behind(file, at, size, [])
    sound.parts = [(at, end - at)]
    return sound


OGG = {  # what a stream begins with: the kind of sound, and how many packets come before it
    b"\x01vorbis": ("vorbis", 3), b"OpusHead": ("opus", 2), b"Speex   ": ("speex", 2), b"\x7fFLAC": ("flac", 0),
}  # fmt: skip


def _ogg(file: BinaryIO, start: int, size: int) -> Sound | None:
    sound: Sound | None = None
    at, before, stream = start, 0, b""
    packets, packet = 0, b""
    while at + 27 <= size:
        file.seek(at)
        head = file.read(27 + 255)
        if head[:4] != b"OggS":
            break
        lengths = head[27 : 27 + head[26]]
        begins, length = at + 27 + len(lengths), sum(lengths)
        at = begins + length
        if sound is None:
            file.seek(begins)
            first = file.read(min(length, 64))
            for sign, (kind, before) in OGG.items():
                if first.startswith(sign):
                    if kind == "flac":  # it says itself how many there are
                        before = 1 + int.from_bytes(first[7:9], "big")
                    sound, stream = Sound(kind, "ogg"), head[14:18]
                    break
            else:
                if first[:7] in (b"\x80theora", b"fishead"):
                    return Sound("film", "ogg")
                continue  # another stream
        if head[14:18] != stream:
            continue
        if packets >= before:
            sound.parts.append((begins, length))
            continue
        file.seek(begins)
        data = file.read(length)
        place = 0
        for step in lengths:
            packet += data[place : place + step]
            place += step
            if step == 255:
                continue
            packets += 1
            for sign in (b"\x03vorbis", b"OpusTags", b""):
                if packets == 2 and packet.startswith(sign):
                    skip = 4 if kind == "flac" else len(sign)
                    sound.tags.append(("vorbis", packet[skip:]))
                    break
            packet = b""
            if packets == before and place < length:
                sound.parts.append((begins + place, length - place))
                break
    return sound


# --- WAV, AIFF and WMA -------------------------------------------------------------------------------------


def _chunked(file: BinaryIO, start: int, size: int, order: str) -> Iterator[tuple[bytes, int, int]]:
    at = start + 12
    while at + 8 <= size:
        file.seek(at)
        name, length = struct.unpack(f"{order}4sI", file.read(8))
        if name == b"data" and length >= 0xFFFFFFF0 or at + 8 + length > size:
            length = size - at - 8  # larger than its number can say, or cut off
        yield name, at + 8, length
        at += 8 + length + length % 2


def _wav(file: BinaryIO, start: int, size: int) -> Sound | None:
    sound = Sound("wav", "wav")
    for name, at, length in _chunked(file, start, size, "<"):
        file.seek(at)
        if name == b"fmt ":
            sound.kind = {0x55: "mp3", 0x50: "mp2"}.get(struct.unpack("<H", file.read(2))[0], "wav")
        elif name == b"data" and not sound.parts:
            sound.parts = [(at, length)]
        elif name.lower() == b"id3 " and length < MOST:
            sound.tags.append(("id3", file.read(length)))
    return sound if sound.parts else None


def _aiff(file: BinaryIO, start: int, size: int) -> Sound | None:
    sound = Sound("aiff", "aiff")
    for name, at, length in _chunked(file, start, size, ">"):
        if name == b"SSND" and not sound.parts:
            sound.parts = [(at + 8, max(0, length - 8))]
        elif name == b"ID3 " and length < MOST:
            file.seek(at)
            sound.tags.append(("id3", file.read(length)))
    return sound if sound.parts else None


_ASF = bytes.fromhex("3026b2758e66cf11a6d900aa0062ce6c")
_ASF_DATA = bytes.fromhex("3626b2758e66cf11a6d900aa0062ce6c")
_ASF_LOCKED = (
    bytes.fromhex("fbb3112223bdd211b4b700a0c955fc6e"),
    bytes.fromhex("14e68a292226174cb935dae07ee9289c"),
)
_ASF_FILM = bytes.fromhex("c0ef19bc4d5bcf11a8fd00805f5c442b")


def _asf(file: BinaryIO, start: int, size: int) -> Sound | None:
    file.seek(start + 16)
    length = int.from_bytes(file.read(8), "little")
    if length > MOST:
        return None
    file.seek(start)
    head = file.read(length)
    if _ASF_FILM in head:
        return Sound("film", "asf")
    sound = Sound("wma", "asf", protected=any(sign in head for sign in _ASF_LOCKED))
    at = start + length
    while at + 24 <= size:
        file.seek(at)
        name, length = file.read(16), int.from_bytes(file.read(8), "little")
        if name == _ASF_DATA:
            sound.parts = [(at + 50, min(length, size - at) - 50)]
        if length < 24:
            break
        at += length
    return sound if sound.parts else None
