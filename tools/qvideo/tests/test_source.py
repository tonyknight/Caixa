"""What there is to take in: what belongs to a video, and what is passed by."""

from __future__ import annotations

from pathlib import Path

import pytest

from qvideo import source
from qvideo.errors import QvideoError


def folder(root: Path, *names: str) -> Path:
    for name in names:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(b"x")
    return root


def said(found: source.Found) -> dict[str, list[str]]:
    return {one.path.name: [other.name for other in one.beside] for one in found.files}


def test_what_lies_beside_a_video_belongs_to_it(tmp_path: Path) -> None:
    found = source.look(
        folder(tmp_path, "(1994) Lake.mpg", "(1994) Lake.jpg", "(1994) Lake.SRT", "(1994) Lake.en.srt", "(1994) Lake.pt-BR.vtt", "(1994) Lake.mpg.xmp",
               "(1994) Lake.extra.srt", "(1994) Lake 2.jpg", "cover.jpg", "Dr. No.mp4", "Dr.srt")
    )  # fmt: skip
    assert said(found) == {
        "(1994) Lake.mpg": ["(1994) Lake.en.srt", "(1994) Lake.jpg", "(1994) Lake.mpg.xmp", "(1994) Lake.pt-BR.vtt", "(1994) Lake.SRT"],
        "Dr. No.mp4": [],
    }  # fmt: skip
    assert found.others == 4


def test_two_videos_of_one_name_and_the_photos_of_a_phone(tmp_path: Path) -> None:
    found = source.look(folder(tmp_path, "a.mov", "a.mp4", "a.srt", "IMG_1.HEIC", "IMG_1.MOV", "IMG_2.jpg", "IMG_2.MOV"))  # fmt: skip
    assert said(found) == {"a.mov": ["a.srt"], "a.mp4": [], "IMG_1.MOV": [], "IMG_2.MOV": ["IMG_2.jpg"]}  # fmt: skip
    assert {one.path.name: [p.name for p in one.photos] for one in found.files if one.photos} == {
        "IMG_1.MOV": ["IMG_1.HEIC"],
        "IMG_2.MOV": ["IMG_2.jpg"],
    }


def test_passed_by(tmp_path: Path) -> None:
    folder(tmp_path, "10 b.mp4", "2 a.mp4", ".hidden/x.mp4", "._2 a.mp4", "Mine.photoslibrary/x.mov", "My Film.imovielibrary/y.mov", "sub/c.mpg", "v/d.mp4", "sub/no ending")  # fmt: skip
    found = source.look(tmp_path, but=tmp_path / "v")
    assert [one.path.name for one in found.files] == ["2 a.mp4", "10 b.mp4", "c.mpg", "no ending"]
    assert found.others == 1 and not found.failed


def test_one_file_alone(tmp_path: Path) -> None:
    folder(tmp_path, "a.mp4", "a.srt", "b.mp4")
    found = source.look(tmp_path / "a.mp4")
    assert found.folder == tmp_path.resolve() and said(found) == {"a.mp4": ["a.srt"]}
    assert found.others == 0
    with pytest.raises(QvideoError, match="There is no"):
        source.look(tmp_path / "c.mp4")
