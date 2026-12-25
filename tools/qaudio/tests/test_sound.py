"""What is inside a file, and the fingerprint of its sound."""

from __future__ import annotations

import hashlib
import shutil
import struct
import subprocess
from pathlib import Path

import audio_family as made
import pytest

from qaudio import mpeg, sound


def look(path: Path) -> sound.Sound:
    said = sound.look(path)
    assert said is not None, path
    return said


KIND = {"wav24": "wav", "adts": "aac"}


def test_the_kind_is_told_by_what_is_inside(family: made.Family) -> None:
    for folder, files in ((family.music, made.MUSIC), (family.radio, made.RADIO)):
        for one in files:
            said = look(folder / one.path)
            assert said.kind == KIND.get(one.kind, one.kind), one.path
            assert said.protected == (one.left == "protected"), one.path
            if not said.protected:
                assert said.seconds == pytest.approx(one.seconds, abs=0.05), one.path
                assert (said.sample_rate, said.channels) == (
                    48000 if one.kind == "opus" else 44100,
                    2,
                ), one.path


def test_what_browsers_play(family: made.Family) -> None:
    plays = {
        one.kind
        for one in made.MUSIC
        if one.left is None and look(family.music / one.path).plays_everywhere
    }
    assert plays == {"mp3", "aac", "flac"}


def test_what_is_no_sound(family: made.Family) -> None:
    for name in made.OTHERS:
        assert sound.look(family.music / name) is None, name


@pytest.mark.parametrize(
    "one", [one for one in made.MUSIC if one.left != "protected"], ids=lambda one: one.path
)
def test_the_fingerprint_is_the_same_without_the_tags(
    family: made.Family, tmp_path: Path, one: made.Made
) -> None:
    """The same sound, made again and left without tags; and once more with others."""
    bare = made.Made(one.path, one.kind, one.tone, seconds=one.seconds)
    made.make(bare, tmp_path)
    said = sound.fingerprint(family.music / one.path, look(family.music / one.path))
    assert sound.fingerprint(tmp_path / one.path, look(tmp_path / one.path)) == said
    assert said != hashlib.sha256().hexdigest()


def test_the_same_sound_has_the_same_fingerprint_and_no_other(family: made.Family) -> None:
    prints: dict[str, set[tuple[int, str]]] = {}
    for one in made.MUSIC:
        if one.left != "protected":
            path = family.music / one.path
            prints.setdefault(sound.fingerprint(path, look(path)), set()).add((one.tone, one.kind))
    assert all(len(who) == 1 for who in prints.values())
    assert len(prints) == len(
        {(one.tone, one.kind) for one in made.MUSIC if one.left != "protected"}
    )


def test_the_bytes_counted_are_those_of_the_rules(family: made.Family) -> None:
    """Worked out here in another way, for the formats that every vault has."""
    path = family.music / "Night Ferry/01.mp3"
    data = path.read_bytes()
    size = 10 + (data[6] << 21 | data[7] << 14 | data[8] << 7 | data[9])
    plain = data[size:-128].lstrip(b"\0")
    assert (
        data[-128:-125] == b"TAG"
        and sound.fingerprint(path, look(path)) == hashlib.sha256(plain).hexdigest()
    )
    path = family.music / "All There Is/3.m4a"
    raw = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-c",
            "copy",
            "-f",
            "data",
            "-map",
            "0:a:0",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    assert sound.fingerprint(path, look(path)) == hashlib.sha256(raw.stdout).hexdigest()


def test_every_tag_around_the_sound_is_left_out(family: made.Family, tmp_path: Path) -> None:
    source = family.music / "Loose/recording 14.mp3"
    said = sound.fingerprint(source, look(source))
    ape = lambda flags: b"APETAGEX" + struct.pack("<IIII8x", 2000, 40, 1, flags)
    behind = [
        b"TAG" + bytes(125),
        b"TAG+" + bytes(223) + b"TAG" + bytes(125),
        ape(0xA0000000) + b"k" * 8 + ape(0x80000000),
        b"LYRICSBEGIN" + b"IND00002" + b"10" + b"000021LYRICS200" + b"TAG" + bytes(125),
        b"LYRICSBEGIN some words LYRICSEND" + b"TAG" + bytes(125),
    ]
    front = [b"", b"ID3\x04\0\0\0\0\0\x14" + bytes(20), b"ID3\x03\0\0\0\0\0\x05hello" + bytes(300)]
    for k, extra in enumerate(behind):
        path = tmp_path / f"{k}.mp3"
        path.write_bytes(front[k % 3] + source.read_bytes() + extra)
        assert sound.fingerprint(path, look(path)) == said, extra


def test_a_file_in_pieces_and_a_film(family: made.Family, tmp_path: Path) -> None:
    run = lambda *words: subprocess.run(["ffmpeg", "-v", "error", "-y", *words], check=True)
    prints = set()
    for name in ("All There Is/3.m4a", "Two Harbours/CD1/01 Salt.m4a"):
        run(
            "-i",
            str(family.music / name),
            "-c:a",
            "copy",
            "-vn",
            "-movflags",
            "frag_keyframe+empty_moov",
            str(tmp_path / "pieces.m4a"),
        )
        said = look(tmp_path / "pieces.m4a")
        assert (said.kind, bool(said.parts)) == ("aac", True)
        prints.add(sound.fingerprint(tmp_path / "pieces.m4a", said))
    assert len(prints) == 2
    run(
        "-f",
        "lavfi",
        "-i",
        "color=size=32x32:duration=0.2",
        "-f",
        "lavfi",
        "-i",
        "sine=duration=0.2",
        "-c:a",
        "aac",
        str(tmp_path / "film.mp4"),
    )
    assert look(tmp_path / "film.mp4").kind == "film"


def test_mp3_lengths(tmp_path: Path) -> None:
    """With what the encoder says, at one rate without it, and at changing rates without it."""
    for k, options in enumerate(
        (
            ["-b:a", "96k"],
            ["-b:a", "96k", "-write_xing", "0"],
            ["-q:a", "5", "-write_xing", "0"],
            ["-b:a", "32k", "-ar", "22050", "-ac", "1", "-write_xing", "0"],
        )
    ):
        path = tmp_path / f"{k}.mp3"
        heard = "aevalsrc='0.3*sin(2*PI*(200+100*t)*t)*lt(mod(t,4),2)':d=20"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", heard, *options, str(path)], check=True
        )
        assert look(path).seconds == pytest.approx(20, abs=0.08), options
    whole = (tmp_path / "2.mp3").read_bytes()
    (tmp_path / "junk.mp3").write_bytes(b"junk" * 50 + whole[:30000] + b"\0" * 777 + whole[30000:])
    assert look(tmp_path / "junk.mp3").seconds == pytest.approx(20, abs=0.2)


def test_chance_is_no_mp3() -> None:
    noise = b"".join(hashlib.sha256(bytes([k % 256, k // 256])).digest() for k in range(8000))
    assert mpeg.find(noise) == -1


def test_a_file_cut_off_is_still_read(family: made.Family, tmp_path: Path) -> None:
    for name in (
        "Night Ferry/01.mp3",
        "All There Is/4.flac",
        "All There Is/5.ogg",
        "Tapes/a.wav",
        "Tapes/c.wma",
    ):
        path = tmp_path / Path(name).name
        data = (family.music / name).read_bytes()
        path.write_bytes(data[: len(data) * 3 // 4])
        assert len(sound.fingerprint(path, look(path))) == 64, name
    for part in (0, 1, 3, 9, 40, 200, 1000):  # and what is hardly a file does no harm
        for name in (
            "Night Ferry/01.mp3",
            "All There Is/4.flac",
            "All There Is/5.ogg",
            "Tapes/a.wav",
            "Tapes/b.aiff",
            "Tapes/c.wma",
            "All There Is/3.m4a",
        ):
            path = tmp_path / f"short{Path(name).suffix}"
            path.write_bytes((family.music / name).read_bytes()[:part])
            sound.look(path)


def test_without_ffmpeg_the_rest_is_read(
    family: made.Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("qaudio.ffmpeg.tool", lambda name="ffmpeg": None)
    assert look(family.music / "Tapes/e.wv").kind == "wavpack"
    assert look(family.music / "Night Ferry/01.mp3").seconds == pytest.approx(0.6, abs=0.05)
    assert shutil.which("ffmpeg")
