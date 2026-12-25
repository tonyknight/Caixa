"""What the tags say under their own names."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import audio_family as made
import pytest

from qaudio import raw, sound


def read(path: Path) -> raw.Raw:
    said = sound.look(path)
    assert said is not None, path
    return raw.read(path, said)


def test_each_tag_keeps_its_own_name(family: made.Family) -> None:
    mp3, mp4, flac = (
        read(family.music / f"All There Is/{name}") for name in ("1.mp3", "3.m4a", "4.flac")
    )
    assert (mp3.family, mp4.family, flac.family) == ("id3", "mp4", "named")
    assert mp3.values["TPE1"] == ["Rui Prado", "Ana Reis"] and mp3.values["TDRL"] == ["1981-05-14"]
    assert mp3.names["TXXX:musicbrainzalbumid"] == "TXXX:MusicBrainz Album Id"
    assert mp3.pairs["TMCL"] == [("cello", "Olle Brandt"), ("voice", "Ana Reis")]
    assert mp4.values["----:performer"] == ["Olle Brandt (cello)", "Ana Reis (voice)"]
    assert mp4.values["desc"] == ["Six ways"] and mp4.values["trkn"] == ["3/6"]
    assert (
        flac.values["comment"] == ["From the quay"]
        and flac.names["musicbrainzalbumid"] == "MUSICBRAINZ_ALBUMID"
    )
    assert {one.cover for one in (mp3, mp4, flac)} == {made.BLUE}


def test_the_buyer_is_never_read(family: made.Family) -> None:
    said = read(family.music / "Bought/01 Pilot.m4a")
    assert said.values["purd"] == ["2009-04-01 10:20:30"]
    assert "uyer" not in repr(said)
    assert "no-one@" not in repr(read(family.music / "All There Is/1.mp3"))


def id3(
    version: int, *frames: tuple[bytes, bytes], flags: int = 0, seven: bool = True, second: int = 0
) -> bytes:
    body = b""
    for name, data in frames:
        size = len(data)
        if version == 4 and seven:
            size = (size >> 7) << 8 | size & 0x7F
        body += name + struct.pack(">IBB", size, 0, second) + data
    return b"ID3" + bytes([version, 0, flags]) + b"\0\0\0\0" + body


def of(data: bytes) -> raw.Raw:
    said = raw.Raw("id3")
    raw._safely(raw._id3, said, data)
    return said


def test_texts_that_are_not_what_they_say() -> None:
    assert of(id3(3, (b"TIT2", b"\0" + "São".encode("latin-1")))).values["TIT2"] == ["São"]
    assert of(id3(3, (b"TIT2", b"\0" + "São".encode("utf-8")))).values["TIT2"] == ["São"]
    assert of(id3(3, (b"TIT2", b"\0\x93Quay\x94"))).values["TIT2"] == ["“Quay”"]
    assert of(id3(3, (b"TIT2", b"\1" + "São\0Rio".encode("utf-16")))).values["TIT2"] == [
        "São",
        "Rio",
    ]
    assert of(id3(4, (b"TIT2", b"\2" + "São".encode("utf-16-be")))).values["TIT2"] == ["São"]
    assert of(id3(3, (b"TIT2", b"Quay"))).values["TIT2"] == ["Quay"]


def test_frames_as_programs_write_them() -> None:
    long = b"\3" + b"x" * 300
    for seven in (True, False):  # iTunes once wrote the sizes of 2.3 into 2.4
        said = of(id3(4, (b"TIT2", long), (b"TPE1", b"\3Ana Reis"), seven=seven))
        assert said.values["TPE1"] == ["Ana Reis"] and len(said.values["TIT2"][0]) == 300, seven
    packed = zlib.compress(b"\3Quay")
    assert of(id3(4, (b"TIT2", struct.pack(">I", 5) + packed), second=0x09)).values["TIT2"] == [
        "Quay"
    ]
    assert of(id3(3, (b"TIT2", struct.pack(">I", 5) + packed), second=0x80 << 0)).values[
        "TIT2"
    ] == ["Quay"]
    assert of(id3(4, (b"TIT2", b"\3Quay"), second=0x04)).values == {}
    assert of(id3(3, (b"APIC", b"\0image/png\0\3\0\xff\0\xff\0"), flags=0x80)).pictures == [
        (3, b"\xff\xff")
    ]
    assert of(id3(3, (b"TIT2", b"\3Quay"), (b"TPE1", b"\3Ana"))[:-3]).values["TIT2"] == ["Quay"]


def test_comments_and_lyrics() -> None:
    com = lambda about, text: (b"COMM", b"\3eng" + about + b"\0" + text)
    assert of(id3(4, com(b"iTunNORM", b" 00000A"), com(b"other", b"a"), com(b"", b"b"))).values[
        "COMM"
    ] == ["b"]
    assert of(id3(4, com(b"", b"b"), com(b"other", b"a"))).values["COMM"] == ["b"]
    timed = (
        b"\3eng\2\1\0"
        + b"The lights\0"
        + struct.pack(">I", 1500)
        + b"\nalong\0"
        + struct.pack(">I", 61250)
        + b" the quay\0"
        + struct.pack(">I", 62000)
    )
    assert of(id3(4, (b"SYLT", timed))).values["SYLT"] == [
        "[00:01.50]The lights\n[01:01.25]along the quay"
    ]


@pytest.mark.parametrize("said, wanted", [("17", ["Rock"]), ("(17)", ["Rock"]), ("(51)(39)", ["Techno-Industrial", "Noise"]),
    ("(4)Eurodisco", ["Disco", "Eurodisco"]), ("Rock\0Folk", ["Rock", "Folk"]), ("(999)", []), ("((live)", ["(live)"]), ("(RX)", ["Remix"]), ("80s", ["80s"])])  # fmt: skip
def test_genres(said: str, wanted: list[str]) -> None:
    assert of(id3(4, (b"TCON", b"\3" + said.encode()))).values.get("TCON", []) == wanted


def test_the_oldest_tag(family: made.Family) -> None:
    said = read(family.music / "Loose/old.mp3")
    assert said.old == {
        "TIT2": "Anchor Chain",
        "TPE1": "Ana Reis",
        "TALB": "Ropes",
        "TYER": "1998",
        "TRCK": "7",
        "TCON": "Folk",
    }


def test_the_other_formats(family: made.Family) -> None:
    assert read(family.music / "Tapes/c.wma").values["date"] == ["1999"]
    assert read(family.music / "Tapes/b.aiff").values["TIT2"] == ["Swell"]
    assert read(family.music / "Tapes/d.opus").values["title"] == ["Neap"]
    assert read(family.music / "Tapes/e.wv").values.get("title") is None


def test_the_fields_of_wav(tmp_path: Path) -> None:
    path = tmp_path / "a.wav"
    made.sound(path, "wav", 500, 0.2)
    data = path.read_bytes()
    info = b"INFO" + b"".join(
        n + struct.pack("<I", len(t)) + t
        for n, t in ((b"INAM", b"Quay\0\0"), (b"IART", b"Ana Reis\0\0"))
    )
    path.write_bytes(
        data[:4]
        + struct.pack("<I", len(data) + len(info))
        + data[8:]
        + b"LIST"
        + struct.pack("<I", len(info))
        + info
    )
    said = read(path)
    assert (said.values["title"], said.values["artist"]) == (["Quay"], ["Ana Reis"])


def test_broken_tags_do_no_harm(family: made.Family, tmp_path: Path) -> None:
    for name in ("1.mp3", "3.m4a", "4.flac", "5.ogg"):
        data = (family.music / "All There Is" / name).read_bytes()
        for k in range(120):
            broken = bytearray(data)
            for place in range(k * 7, min(len(data), 6000), 97):
                broken[place] = (broken[place] + 1 + k) % 256
            path = tmp_path / name
            path.write_bytes(broken)
            said = sound.look(path)
            if said is not None:
                raw.read(path, said)
