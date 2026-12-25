"""What browsers cannot play becomes what they can: nothing is lost that was there, and nothing is done twice."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import audio_family as made
import pytest
from audio_family import Family

from qaudio import convert, ffmpeg, importer, scan, sound, telling
from qaudio.errors import QaudioError
from qaudio.vault import Vault


def samples(path: Path, form: str = "pcm_s24le") -> bytes:
    asked = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-map",
        "0:a:0",
        "-c:a",
        form,
        "-f",
        "hash",
        "-",
    ]
    return subprocess.run(asked, check=True, capture_output=True).stdout


def converted(source: Path, folder: Path) -> tuple[Path, sound.Sound]:
    said = sound.look(source)
    assert said is not None
    target = folder / ("made" + convert.ending(said))
    return target, convert.convert(source, said, target)


@pytest.mark.parametrize("name", ["All There Is/6.m4a", "Tapes/a.wav", "Tapes/b.aiff"])
def test_what_lost_nothing_becomes_flac_with_the_same_samples(
    tmp_path: Path, family: Family, name: str
) -> None:
    target, there = converted(family.music / name, tmp_path)
    before = sound.look(family.music / name)
    assert (
        before is not None
        and there.kind == "flac"
        and samples(target) == samples(family.music / name)
    )
    assert (there.bit_depth, there.sample_rate, there.channels) == (
        before.bit_depth,
        before.sample_rate,
        before.channels,
    )
    assert not list(tmp_path.glob("*.part"))


@pytest.mark.parametrize(
    "name", ["All There Is/5.ogg", "Tapes/c.wma", "Tapes/d.opus", "Tapes/e.wv"]
)
def test_the_rest_becomes_aac(tmp_path: Path, family: Family, name: str) -> None:
    target, there = converted(family.music / name, tmp_path)
    assert (
        there.kind == "aac"
        and there.plays_everywhere
        and there.channels == 2
        and abs(there.seconds - 0.6) < 0.1
    )
    first = target.read_bytes()
    assert first.index(b"moov") < first.index(b"mdat")
    converted(family.music / name, tmp_path)
    assert target.read_bytes() == first  # the same each time


def test_aac_without_a_container_keeps_its_sound(tmp_path: Path, family: Family) -> None:
    target, there = converted(family.music / "Tapes/f.aac", tmp_path)
    assert there.kind == "aac" and samples(target, "pcm_s16le") == samples(
        family.music / "Tapes/f.aac", "pcm_s16le"
    )


def test_rare_sounds(tmp_path: Path) -> None:
    for name, asked, kind, rate, depth in (
        ("a.wav", ["-ar", "96000", "-c:a", "pcm_f32le"], "flac", 96000, 24),
        ("b.wav", ["-ar", "8000", "-c:a", "adpcm_ima_wav"], "flac", 8000, 16),
        ("c.wv", ["-ar", "192000", "-c:a", "wavpack"], "aac", 48000, None),
        ("d.ogg", ["-c:a", "flac"], "flac", 44100, 16),
    ):
        source = tmp_path / name
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=440:d=1:r=44100", *asked, source],
            check=True,
        )
        folder = tmp_path / name[0]
        folder.mkdir()
        _target, there = converted(source, folder)
        assert (there.kind, there.sample_rate, there.bit_depth) == (kind, rate, depth), name


def test_what_is_broken_is_said(tmp_path: Path, family: Family) -> None:
    cut = tmp_path / "cut.m4a"
    cut.write_bytes((family.music / "All There Is/6.m4a").read_bytes()[:9000])
    said = sound.look(family.music / "All There Is/6.m4a")
    assert said is not None
    with pytest.raises(QaudioError):
        convert.convert(cut, said, tmp_path / "x.flac")
    assert os.listdir(tmp_path) == ["cut.m4a"]


def test_a_converted_file_is_known_when_it_comes_again(tmp_path: Path, own_family: Family) -> None:
    source = tmp_path / "from"
    source.mkdir()
    shutil.copy2(own_family.music / "Tapes/a.wav", source / "a.wav")
    with Vault.create(tmp_path / "v") as vault:
        [one] = importer.take_in(vault, source, move=True).outcomes
        assert one.action == "convert" and (source / "a.wav").exists()
        shutil.copy2(own_family.music / "Tapes/b.aiff", source / "b.aiff")
        again = importer.take_in(vault, source, move=True)
        assert [(o.source.name, o.outcome) for o in again.outcomes] == [
            ("b.aiff", "transferred"),
            ("a.wav", "skipped"),
        ]
        assert (source / "a.wav").exists() and "so it was left" in again.outcomes[1].reason
        text = (vault.root / one.destination).stat()
        assert text.st_mtime_ns == (source / "a.wav").stat().st_mtime_ns


def test_without_ffmpeg_it_is_said_once(
    tmp_path: Path, own_family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ffmpeg, "tool", lambda name="ffmpeg": None)
    with Vault.create(tmp_path / "v") as vault:
        result = importer.take_in(vault, own_family.music / "Tapes")
        said = telling.imported(result, vault.purpose)
        assert (
            not result.of("transferred")
            and said.count("FFmpeg") == 1
            and ffmpeg.how_to_install() in said
        )
        assert len(result.of("skipped")) == 6
    with Vault.create(own_family.music / "Tapes", in_place=True) as vault:
        report = scan.scan(vault)
        assert (
            report.copies.waiting == 5
            and telling.scanned(report, vault.purpose).count("FFmpeg") == 1
        )  # (WAV plays)
        monkeypatch.undo()
        assert scan.scan(vault).copies.made == 5


def test_beside_a_folder_used_where_it_lies(own_family: Family) -> None:
    root = own_family.music
    with Vault.create(root, in_place=True) as vault:
        report = scan.scan(vault, workers=2)
        wanted = {
            one.path
            for one in made.MUSIC
            if one.kind in ("alac", "aiff", "wma", "vorbis", "opus", "wavpack", "adts")
        }
        rows = vault.database.execute(
            "SELECT file_path, sound_sha256, playable_path FROM cx_recording WHERE playable_path IS NOT NULL"
        ).fetchall()
        assert {path for path, *_ in rows} == wanted and report.copies.made == len(wanted)
        for path, heard, there in rows:
            assert there in (f".qaudio/playable/{heard}.m4a", f".qaudio/playable/{heard}.flac")
            said = sound.look(root / there)
            assert said is not None and said.plays_everywhere
        assert {file.name for file in vault.playable.iterdir()} == {
            Path(there).name for *_, there in rows
        }
        assert any(
            ".qaudio/playable/" in file.read_text("utf-8")
            for file in (vault.page / "data" / "songs").iterdir()
        )
        # a file that is gone, and a copy that is gone
        gone, kept = root / rows[0][0], root / rows[1][2]
        gone.unlink()
        kept.unlink()
        assert (
            scan.scan(vault).copies.made == 1
            and kept.is_file()
            and not (root / rows[0][2]).exists()
        )
        assert not scan.scan(vault)
