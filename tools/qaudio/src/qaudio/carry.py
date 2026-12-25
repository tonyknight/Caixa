"""Tags carried into another container (D12): every tag that was read, under the name the new file has for
it, so that reading the new file gives the same values. qaudio writes no other tags anywhere."""

from __future__ import annotations

import re
import shutil
import struct
from pathlib import Path
from typing import Iterable, Iterator

from qaudio import tags
from qaudio.errors import QaudioError
from qaudio.raw import Raw, plain
from qaudio.sound import CHUNK, _atoms, _inside, _top
from qaudio.tags import Asked

Named = list[tuple[str, list[str]]]

FREE = "----:"
COLUMNS = (
    tags.TITLE, tags.ARTIST, tags.ARTISTS, tags.ALBUM, *tags.ROLES.values(), tags.SHOW, tags.GENRE, tags.COMPILATION, tags.BPM,
    tags.RATING, *tags.TEXTS.values(), *(asked for asked, _form in tags.CODES.values()), tags.RELEASE_TYPE, tags.FIRST, tags.FIRST_YEAR,
    tags.BROADCAST, tags.PURCHASED, *tags.SORTS.values(), *tags.IDS.values(), *tags.NUMBERS.values(), tags.LYRICS,
)  # fmt: skip
# Said of the old sound, and not true of the new one.
OLD = {"encoder", "encodedby", "encodersettings", "encoding", "r128trackgain", "r128albumgain"}
LARGEST = (1 << 24) - 100  # what fits into one block of a FLAC file


def renamed(raw: Raw, family: str) -> Named:
    """What the tags say under the names of `family`: `mp4`, or `named` as in FLAC."""
    values = {name: list(said) for name, said in raw.values.items()}
    if raw.family == family:
        return [
            (raw.names.get(name, name), said) for name, said in values.items() if name not in OLD
        ]
    found: Named = []

    def take(asked: Asked, targets: Iterable[str] | None = None) -> None:
        """The first tag there is under the first name, the second under the second."""
        there = [key for name in getattr(asked, raw.family) if (key := _key(raw, name)) in values]
        waiting = iter(getattr(asked, family) if targets is None else targets)
        for key in there:
            target = next(waiting, None)
            said = values.pop(key)
            if key == "POPM":
                said = [str(20 * tags.popularity(int(said[0])))]
            if target is not None:
                found.append((target, said))
            elif family == "mp4" and raw.family == "named":
                found.append((FREE + raw.names[key], said))

    if raw.family == "id3":
        _oldest(raw, values)
        tags.day_and_year(values)
    if "TDRL" in values:
        take(Asked(("TDRL",), (), ()), ("RELEASEDATE",) if family == "named" else ("©day",))
        take(tags.RECORDED._replace(id3=("TXXX:RECORDINGDATE", "TDRC")))
    else:
        take(tags.DAY, ("DATE", "YEAR") if family == "named" else None)
        take(tags.RECORDED)
    for asked, totals, atom, name in (
        (tags.TRACK, tags.TRACKS, "trkn", "TRACK"),
        (tags.DISC, tags.DISCS, "disk", "DISC"),
    ):
        found += _numbered(raw, values, asked, totals, atom, name, family)
    for asked in COLUMNS:
        take(asked)
    for pairs in raw.pairs.values():
        for role, who in pairs:
            known = tags.CREW.get(role.lower())
            target = getattr(tags.ROLES[known or "performer"], family)[-1]
            found.append((target, [who if known or not role else f"{who} ({role})"]))
    for key, said in values.items():
        start, colon, free = raw.names.get(key, key).partition(":")
        if raw.family == "named":
            start, colon, free = "", ":", start
        if colon and free.strip() and plain("x:" + free)[2:] not in OLD:
            found.append((FREE + free if family == "mp4" else free, said))
    return found


def _key(raw: Raw, name: str) -> str:
    return plain("x:" + name)[2:] if raw.family == "named" else plain(name)


def _oldest(raw: Raw, values: dict[str, list[str]]) -> None:
    """An ID3v1 tag counts where nothing else says it."""
    same = {"TYER": ("TDRC", "TDRL", "TYER")}
    for name, said in raw.old.items():
        if not any(one in values for one in same.get(name, (name,))):
            values[name] = [said]


def _numbered(
    raw: Raw,
    values: dict[str, list[str]],
    asked: Asked,
    totals: Asked,
    atom: str,
    name: str,
    family: str,
) -> Named:
    """The number of a song or a disc, and how many there are."""

    def first(names: Iterable[str]) -> str:
        said = [values.pop(key)[0] for one in names if (key := _key(raw, one)) in values]
        return said[0] if said else ""

    number, _slash, count = first(getattr(asked, raw.family)).partition("/")
    count = count.strip() or first(getattr(totals, raw.family))
    number = number.strip()
    if family == "named":
        pairs = [(f"{name}NUMBER", number), (f"{name}TOTAL", count)]
        return [(one, [said]) for one, said in pairs if said.strip("0")]
    if all(not one or (one.isdecimal() and int(one) < 1 << 16) for one in (number, count)):
        return [(atom, [f"{number or 0}/{count or 0}"])] if number or count else []
    return [(f"{FREE}{name}NUMBER", [number])]


# --- FLAC ------------------------------------------------------------------------------------------------


def flac(source: Path, target: Path, raw: Raw) -> None:
    """The sound of a FLAC file with these tags and pictures, and no others."""
    with open(source, "rb") as file, open(target, "wb") as made:
        if file.read(4) != b"fLaC":
            raise QaudioError("FFmpeg did not write a FLAC file")
        blocks, last = [], False
        while not last:
            head = file.read(4)
            last, kind, size = bool(head[0] & 0x80), head[0] & 0x7F, int.from_bytes(head[1:], "big")
            content = file.read(size)
            if kind in (0, 3):  # what the sound is like, and where in it one can begin
                blocks.append((kind, content))
        blocks.append((4, _comments(renamed(raw, "named"))))
        blocks += [(6, block) for block in _pictures(raw)]
        blocks.append((1, bytes(4096)))  # room to correct a tag without writing the file again
        made.write(b"fLaC")
        for number, (kind, content) in enumerate(blocks, start=1):
            made.write(
                bytes([kind | (0x80 if number == len(blocks) else 0)])
                + len(content).to_bytes(3, "big")
                + content
            )
        shutil.copyfileobj(file, made, CHUNK)


def _comments(named: Named) -> bytes:
    said = []
    for name, values in named:
        name = _vorbis(name)
        if name.isascii() and name.isprintable() and "=" not in name:
            said += [f"{name}={value}".encode() for value in values]
    while sum(map(len, said)) > LARGEST:
        said.remove(max(said, key=len))
    vendor = b"qaudio"
    return b"".join(
        [
            struct.pack("<I", len(vendor)),
            vendor,
            struct.pack("<I", len(said)),
            *(struct.pack("<I", len(one)) + one for one in said),
        ]
    )


def _vorbis(name: str) -> str:
    """`MusicBrainz Album Id` as it is written in a Vorbis comment."""
    first, space, rest = name.upper().partition(" ")
    return f"{first}_{rest.replace(' ', '')}" if space and first == "MUSICBRAINZ" else name.upper()


def _pictures(raw: Raw) -> Iterator[bytes]:
    for kind, data in raw.pictures:
        if len(data) < LARGEST:
            form = b"image/png" if data[:4] == b"\x89PNG" else b"image/jpeg"
            yield struct.pack(">II", kind, len(form)) + form + bytes(20) + struct.pack(
                ">I", len(data)
            ) + data


# --- MP4 -------------------------------------------------------------------------------------------------


def mp4(source: Path, target: Path, raw: Raw) -> None:
    """The sound of an M4A file with these tags and the cover, and no others; what describes the sound is in
    front of it, so that it plays while it is being fetched."""
    with open(source, "rb") as file, open(target, "wb") as made:
        top = {name: (first, last) for name, first, last in _top(file, source.stat().st_size)}
        if not {b"ftyp", b"moov", b"mdat"} <= set(top):
            raise QaudioError("FFmpeg did not write an M4A file")

        def content(name: bytes) -> bytes:
            file.seek(top[name][0])
            return file.read(top[name][1] - top[name][0])

        ftyp = _atom(b"ftyp", content(b"ftyp"))
        old = content(b"moov")
        moov = b"".join(
            _atom(name, old[first:last]) for name, first, last in _atoms(old) if name != b"udta"
        )
        moov += _atom(b"udta", _atom(b"meta", bytes(4) + _HANDLER + _atom(b"ilst", _atoms_of(raw))))
        first, last = top[b"mdat"]
        head = struct.pack(">I4sQ", 1, b"mdat", last - first + 16)
        moved = len(ftyp) + 8 + len(moov) + len(head) - first
        made.write(ftyp + _atom(b"moov", _moved(moov, moved)) + head)
        file.seek(first)
        left = last - first
        while left and (data := file.read(min(CHUNK, left))):
            left -= made.write(data)


def _atom(name: bytes, content: bytes) -> bytes:
    return struct.pack(">I4s", len(content) + 8, name) + content


_HANDLER = _atom(b"hdlr", bytes(8) + b"mdirappl" + bytes(9))


def _moved(moov: bytes, by: int) -> bytes:
    """The tables that say where in the file the sound is, when that has moved."""
    changed = bytearray(moov)
    for name, first, last in _atoms(moov):
        if name != b"trak":
            continue
        for table, form in (("stco", ">I"), ("co64", ">Q")):
            where = _inside(moov, f"mdia/minf/stbl/{table}", first, last)
            if where:
                each = struct.calcsize(form)
                for number in range(struct.unpack_from(">I", moov, where[0] + 4)[0]):
                    at = where[0] + 8 + number * each
                    struct.pack_into(form, changed, at, struct.unpack_from(form, moov, at)[0] + by)
    return bytes(changed)


def _atoms_of(raw: Raw) -> bytes:
    made = b""
    for name, values in renamed(raw, "mp4"):
        made += _said(name, values)
    cover = raw.cover
    if cover:
        made += _atom(b"covr", _data(14 if cover[:4] == b"\x89PNG" else 13, cover))
    return made


def _data(kind: int, value: bytes) -> bytes:
    return _atom(b"data", struct.pack(">II", kind, 0) + value)


def _said(name: str, values: list[str]) -> bytes:
    if name.startswith(FREE):
        place = _atom(b"mean", bytes(4) + b"com.apple.iTunes") + _atom(
            b"name", bytes(4) + name[len(FREE) :].encode()
        )
        return _atom(b"----", place + b"".join(_data(1, one.encode()) for one in values))
    atom = name.encode("latin-1")
    if name in ("trkn", "disk"):
        number, _slash, count = values[0].partition("/")
        return _atom(
            atom,
            _data(
                0, struct.pack(">HHHH", 0, int(number), int(count), 0)[: 8 if name == "trkn" else 6]
            ),
        )
    if name == "cpil":
        yes = tags.YES.get(values[0].lower())
        return b"" if yes is None else _atom(atom, _data(21, bytes([yes])))
    if name == "tmpo":
        if not re.fullmatch(r"\d{1,4}", values[0]):
            return _said(FREE + "BPM", values)
        return _atom(atom, _data(21, struct.pack(">H", int(values[0]))))
    return _atom(atom, b"".join(_data(1, one.encode()) for one in values))
