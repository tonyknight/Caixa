"""The made-up videos themselves: the same on every run, and nobody's."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import large_library
from video_family import BUYER, HOME, MUSIC, WITH_HOME, WITH_MUSIC, Family, build, probe


def prints(family: Family) -> dict[str, str]:
    return {
        path.relative_to(family.root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in family.root.rglob("*")
        if path.is_file()
    }


def test_they_are_the_same_on_every_run(family: Family, tmp_path: Path) -> None:
    again, first = prints(build(tmp_path)), prints(family)
    assert {name for name in first if again[name] != first[name]} == set()


def test_every_file_has_its_place_or_a_reason(family: Family) -> None:
    for folder, files, others in ((family.music, MUSIC, WITH_MUSIC), (family.home, HOME, WITH_HOME)):  # fmt: skip
        there = {one.relative_to(folder).as_posix() for one in folder.rglob("*") if one.is_file()}
        assert there == {made.path for made in files} | set(others)
        assert all((made.place is None) != (made.left is None) for made in files)
        places = [made.place for made in files if made.place]
        assert len(places) == len(set(places))


def test_every_kind_is_among_them(family: Family) -> None:
    kinds = set()
    for folder, files in ((family.music, MUSIC), (family.home, HOME)):
        for made in files:
            if made.left not in ("copy-protected", "cannot be read"):
                streams = probe(folder / made.path)["streams"]
                kinds.add("+".join(sorted(one["codec_name"] for one in streams)))
    assert kinds == {
        "aac+h264", "h264+mp3", "h264", "aac+hevc", "opus+vp9", "av1+opus", "mp2+mpeg2video", "mp3+mpeg4",
        "dvvideo+pcm_s16le", "wmav2+wmv2", "ac3+h264",
    }  # fmt: skip


def test_what_is_written_in_them(family: Family) -> None:
    def said(path: Path) -> dict[str, object]:
        ran = subprocess.run(["exiftool", "-j", "-G1", str(path)], capture_output=True, check=True)
        read: dict[str, object] = json.loads(ran.stdout)[0]
        return read

    photo, clip = said(family.home / "phone/IMG_2001.JPG"), said(family.home / "phone/IMG_2001.MOV")
    assert photo["Apple:ContentIdentifier"] == clip["Keys:ContentIdentifier"]
    assert said(family.home / "boat.xmp")["XMP-iptcExt:PersonInImage"] == "Rui Prado"
    assert said(family.music / "bought.m4v")["ItemList:AppleStoreAccount"] == BUYER


def test_a_very_large_library_is_the_same_on_every_run_and_nobodys() -> None:
    music, home = large_library.music(400), large_library.home(400)
    assert music == large_library.music(400) and home == large_library.home(400)
    assert len({one.path for one in music}) == len({one.path for one in home}) == 400
    assert 5 < len({one.artist for one in music}) < 100
    assert any(one.year is None for one in music) and any(one.day is None for one in home)
    assert len({tag for one in home for tag in one.people + one.subjects}) > 10
