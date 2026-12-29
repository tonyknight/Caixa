"""What is inside a file, who plays it, and what it is known by."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import kinds_page
import pytest
from video_family import HOME, MUSIC, Family, Made, film, tags, turned

from qvideo.film import Unreadable, look, plays, prints

INSIDE = {
    "avc": ("h264", "aac"), "avc-mp3": ("h264", "mp3"), "silent": ("h264", None), "hevc": ("hevc", "aac"), "vp9": ("vp9", "opus"),
    "av1": ("av1", "opus"), "mpeg2": ("mpeg2video", "mp2"), "mpeg4": ("mpeg4", "mp3"), "dv": ("dvvideo", "pcm_s16le"),
    "wmv": ("wmv2", "wmav2"), "ac3": ("h264", "ac3"),
}  # fmt: skip
CONTAINERS = {"m4v": "mp4", "mkv": "matroska", "mpg": "mpeg", "wmv": "asf"}
WHOLE = [one for one in MUSIC + HOME if one.left is None]


def of(family: Family, made: Made) -> Path:
    return (family.music if made in MUSIC else family.home) / made.path


@pytest.mark.parametrize("made", WHOLE, ids=lambda made: made.path)
def test_what_is_inside_every_made_up_video(family: Family, made: Made) -> None:
    path = of(family, made)
    said = look(path)
    assert said is not None
    ending = path.suffix[1:].lower()
    assert (said.container, said.picture, said.sound) == (
        CONTAINERS.get(ending, ending),
        *INSIDE[made.kind],
    )
    assert said.plays == made.plays
    assert said.seconds == pytest.approx(made.seconds, abs=0.2)
    size = (768, 576) if made.kind == "dv" else (160, 120)
    assert (said.width, said.height) == made.gives.get("size", size)
    assert said.frame_rate == (25 if made.kind in ("dv", "mpeg2") else 10)
    assert not said.locked and said.bit_rate


def test_what_cannot_be_taken(family: Family) -> None:
    locked = look(family.music / "[Marta Quill] [Locked] [2008].m4v")
    assert locked is not None and locked.locked
    with pytest.raises(Unreadable, match="cannot be read"):
        look(family.music / "[Marta Quill] [Broken] [2009].mp4")


def test_what_is_no_video(family: Family, tmp_path: Path) -> None:
    song, code, empty = (tmp_path / name for name in ("song.m4a", "page.ts", "empty.mp4"))
    sine = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1"]
    subprocess.run([*sine, "-c:a", "aac", str(song)], check=True)
    code.write_text("export const G = 1;\n" * 50)
    empty.touch()
    others = [family.music / "[The Paper Lanterns] [Night Ferry] [1981].jpg", family.music / "notes.txt", family.home / "boat.xmp"]  # fmt: skip
    for path in (song, code, *others):
        assert look(path) is None, path.name
    song.rename(renamed := song.with_suffix(".mp4"))  # (it says that it is one)
    for path in (empty, renamed):
        with pytest.raises(Unreadable):
            look(path)


def test_what_is_inside_decides_not_the_ending(family: Family, tmp_path: Path) -> None:
    for number, made in enumerate((MUSIC[0], MUSIC[6], MUSIC[13], HOME[1], HOME[4], HOME[-1])):
        path = tmp_path / f"{number}.data"
        path.write_bytes(of(family, made).read_bytes())
        assert look(path) is not None, made.path


def test_a_film_sent_through_the_air(tmp_path: Path) -> None:
    for name in ("one.ts", "one.mts"):
        path = tmp_path / name
        how = ["-f", "mpegts"] + (["-mpegts_m2ts_mode", "1"] if name == "one.mts" else [])
        kinds_page.make(path, f"{kinds_page.H264} {kinds_page.AAC} {' '.join(how)}")
        said = look(path)
        assert said is not None and (said.container, said.plays) == ("mpegts", "no")


def test_the_rule_for_browsers(tmp_path: Path) -> None:
    """Every kind of `kinds_page.py`, which Chromium was asked about."""
    kinds_page.build(tmp_path)
    for name, _how, rule in kinds_page.KINDS:
        said = look(tmp_path / name)
        assert said is not None and said.plays == rule, name
    assert plays("webm", "h264", "yuv420p", "opus") == "some"


# --- Fingerprints ----------------------------------------------------------------------------------


def known(path: Path) -> tuple[str, str]:
    said = look(path)
    assert said is not None
    return prints(path, said.parts)


@pytest.mark.parametrize("name", ["one.mp4", "one.mov"])
def test_what_is_written_in_a_file_changes_nothing_it_is_known_by(
    tmp_path: Path, name: str
) -> None:
    path = tmp_path / name
    film(path, "avc", 60)
    file, seen = known(path)
    assert file == hashlib.sha256(path.read_bytes()).hexdigest() != seen
    tags(Keys_CreationDate="2004:07:04 18:30:05+01:00", XMP_PersonInImage=["Ana Cruz"])(path)
    assert known(path)[0] != file and known(path)[1] == seen
    turned(path)  # (written anew by another program, with the picture turned by a note)
    assert known(path)[1] == seen


def test_another_picture_is_another_film(tmp_path: Path) -> None:
    one, other = tmp_path / "one.mp4", tmp_path / "other.mp4"
    film(one, "avc", 60)
    film(other, "avc", 61)
    assert known(one)[1] != known(other)[1]


def test_of_any_other_kind_the_whole_file_counts(tmp_path: Path) -> None:
    path = tmp_path / "one.mkv"
    film(path, "avc", 60)
    assert known(path) == (hashlib.sha256(path.read_bytes()).hexdigest(),) * 2


def test_media_data_in_several_pieces(tmp_path: Path) -> None:
    path = tmp_path / "live.mp4"
    kinds_page.make(path, f"{kinds_page.H264} {kinds_page.AAC} -g 5 -movflags frag_keyframe+empty_moov", 2)  # fmt: skip
    said = look(path)
    assert said is not None and len(said.parts) > 2
    data = path.read_bytes()
    inside = b"".join(data[start : start + size] for start, size in said.parts)
    assert prints(path, said.parts)[1] == hashlib.sha256(inside).hexdigest()
