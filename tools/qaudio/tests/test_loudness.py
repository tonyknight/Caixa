"""How loud things are: what FFmpeg says of each, and of an album as if it were one piece."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

from qaudio import ffmpeg, importer, loudness, scan
from qaudio.vault import Vault


def tone(path: Path, volume: float, seconds: float, album: str, title: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    heard = f"aevalsrc={volume}*sin(2000*t)*(0.6+0.4*sin(2*t)):s=48000:d={seconds}"
    said = [
        "-metadata",
        f"title={title}",
        "-metadata",
        f"album={album}",
        "-metadata",
        "artist=Ana Reis",
    ]
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", heard, "-c:a", "flac", *said, path],
        check=True,
    )


@pytest.fixture
def songs(tmp_path: Path) -> Path:
    if ffmpeg.tool() is None:
        pytest.skip("FFmpeg is not installed")
    folder = tmp_path / "songs"
    for name, volume, seconds, album in (
        ("a", 0.9, 5, "One"),
        ("b", 0.05, 9, "One"),
        ("c", 0.3, 4, "Two"),
        ("d", 0.0, 2, "Two"),
        ("e", 0.2, 3, ""),
    ):
        tone(folder / f"{name}.flac", volume, seconds, album, name.upper())
    return folder


def by_ffmpeg(*paths: Path) -> float:
    """The integrated loudness of files one after the other, as FFmpeg has it."""
    given = [word for path in paths for word in ("-i", str(path))]
    joined = (
        "".join(f"[{n}:a]" for n in range(len(paths))) + f"concat=n={len(paths)}:v=0:a=1,ebur128"
    )
    said = subprocess.run(
        ["ffmpeg", "-hide_banner", *given, "-filter_complex", joined, "-f", "null", "-"],
        capture_output=True,
        text=True,
    ).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", said)[-1])


def rows(vault: Vault) -> dict[str, tuple[Any, ...]]:
    found = vault.database.execute(
        "SELECT cx_title, loudness_lufs, loudest_peak_dbfs, loudness_measured_at IS NOT NULL FROM cx_recording"
    )
    return {title: said for title, *said in found}


def albums(vault: Vault) -> dict[str, tuple[Any, ...]]:
    found = vault.database.execute(
        "SELECT cx_album, loudness_lufs, loudness_measured_at IS NOT NULL FROM cx_release"
    )
    return {title: (loud, bool(done)) for title, loud, done in found}


def test_songs_and_albums(tmp_path: Path, songs: Path) -> None:
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, songs)
        assert loudness.keep(vault, workers=2).measured == 5
        said = rows(vault)
        for name in "abce":
            assert said[name.upper()][0] == pytest.approx(
                by_ffmpeg(songs / f"{name}.flac"), abs=0.11
            )
        assert said["A"][1] == pytest.approx(-0.9, abs=0.1)  # 0.9 of the most there is
        assert said["D"] == [None, None, 1]  # silence, and not heard again
        there = albums(vault)
        # (the few blocks that would reach over from one song into the next are in no song)
        assert there["One"] == (
            pytest.approx(by_ffmpeg(songs / "a.flac", songs / "b.flac"), abs=0.25),
            True,
        )
        assert there["Two"][0] == said["C"][0]
        assert loudness.keep(vault).measured == 0
        text = (vault.page / "data" / "albums.js").read_text("utf-8")
        assert f'"loud":[{round(there["One"][0] * 10)},{round(there["Two"][0] * 10)}]' in text


def test_stopped_it_goes_on_with_the_album_it_was_at(
    tmp_path: Path, songs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(loudness, "PIECE", 1)
    monkeypatch.setattr("qaudio.parallel.AHEAD", 1)
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, songs)
        first = loudness.keep(vault, workers=1, cancelled=lambda: True)
        assert first.stopped and 1 <= first.measured < 5
        loudness.keep(vault)
        whole = rows(vault), albums(vault)
        assert all(done for *_, done in whole[0].values()) and all(
            done for _loud, done in whole[1].values()
        )
    with Vault.create(tmp_path / "w") as other:
        importer.take_in(other, songs)
        loudness.keep(other)
        assert (rows(other), albums(other)) == whole


def test_an_album_with_another_song_is_heard_again(tmp_path: Path, songs: Path) -> None:
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, songs)
        loudness.keep(vault)
        before = albums(vault)
        tone(tmp_path / "more" / "f.flac", 0.95, 12, "Two", "F")
        importer.take_in(vault, tmp_path / "more")
        assert (
            albums(vault)["Two"] == (before["Two"][0], False)
            and albums(vault)["One"] == before["One"]
        )
        assert loudness.keep(vault).measured == 3  # the new one, and the two of its album
        assert albums(vault)["Two"][0] > before["Two"][0] + 3
        # another sound under the same name
        [(path,)] = vault.database.execute(
            "SELECT file_path FROM cx_recording WHERE cx_title = 'A'"
        )
        (vault.root / path).unlink()
        tone(vault.root / path, 0.1, 5, "One", "A")
        scan.scan(vault)
        assert (
            rows(vault)["A"][2] == 0
            and loudness.keep(vault).measured == 2
            and rows(vault)["A"][0] < -20
        )


def test_without_ffmpeg_nothing_is_measured(
    tmp_path: Path, songs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, songs)
        monkeypatch.setattr(ffmpeg, "tool", lambda name="ffmpeg": None)
        report = loudness.keep(vault)
        assert report.measured == 0 and report.waiting == len(loudness.waiting(vault)) == 5
