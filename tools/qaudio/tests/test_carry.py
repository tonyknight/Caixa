"""Tags carried into another container say the same there, to qaudio and to other programs."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Callable

import audio_family as made
import mutagen
import pytest
from audio_family import Family

from qaudio import carry, raw, sound, tags
from qaudio.raw import Raw

WRITE: dict[str, Callable[[Path, Path, Raw], None]] = {"flac": carry.flac, "m4a": carry.mp4}


@pytest.fixture(scope="session")
def bare(tmp_path_factory: pytest.TempPathFactory, family: Family) -> dict[str, Path]:
    """A FLAC and an M4A as FFmpeg writes them."""
    folder = tmp_path_factory.mktemp("bare")
    source = family.music / "Tapes" / "a.wav"
    made: dict[str, Path] = {}
    for ending, codec in (("flac", "flac"), ("m4a", "aac")):
        made[ending] = folder / f"bare.{ending}"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                source,
                "-map_metadata",
                "-1",
                "-c:a",
                codec,
                made[ending],
            ],
            check=True,
        )
    return made


def heard(path: Path) -> bytes:
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-f", "hash", "-"],
        check=True,
        capture_output=True,
    ).stdout


def carried(source: Raw, ending: str, bare: dict[str, Path], folder: Path) -> tuple[Path, Raw]:
    target = folder / f"made.{ending}"
    WRITE[ending](bare[ending], target, source)
    assert heard(target) == heard(bare[ending])
    said = sound.look(target)
    assert said is not None and said.plays_everywhere
    return target, raw.read(target, said)


def says(one: tags.Tags) -> dict[str, Any]:
    return {
        "values": one.values, "credits": set(one.credits), "genres": one.genres, "lyrics": one.lyrics, "sorts": one.sort_names,
        "ids": one.musicbrainz_ids, "many": one.of_many, "cover": one.cover,
    }  # fmt: skip


@pytest.mark.parametrize("ending", ["flac", "m4a"])
@pytest.mark.parametrize("shows", [False, True])
def test_every_file_of_the_family_says_the_same_in_another_container(
    tmp_path: Path, family: Family, bare: dict[str, Path], ending: str, shows: bool
) -> None:
    files = (
        [(family.radio, one) for one in made.RADIO]
        if shows
        else [(family.music, one) for one in made.MUSIC]
    )
    for folder, one in files:
        path = folder / one.path
        said = sound.look(path)
        assert said is not None
        source = raw.read(path, said)
        _target, there = carried(source, ending, bare, tmp_path)
        before = tags.make(raw.read(path, said), path.stem, shows)
        assert says(tags.make(there, path.stem, shows)) == says(before), one.path


def test_other_programs_read_them_too(
    tmp_path: Path, family: Family, bare: dict[str, Path]
) -> None:
    path = family.music / "All There Is" / "1.mp3"
    said = sound.look(path)
    assert said is not None
    source = raw.read(path, said)
    target, _ = carried(source, "flac", bare, tmp_path)
    flac = mutagen.File(target)
    assert (
        flac["title"] == ["Salt and Rope 1"]
        and flac["artist"] == ["Rui Prado", "Ana Reis"]
        and flac["tracktotal"] == ["6"]
    )
    assert (
        flac["musicbrainz_albumid"] == [made.ID["release"]]
        and flac.pictures[0].data == made.BLUE
        and flac.pictures[0].type == 3
    )
    target, _ = carried(source, "m4a", bare, tmp_path)
    mp4 = mutagen.File(target)
    assert (
        mp4["\xa9nam"] == ["Salt and Rope 1"]
        and mp4["trkn"] == [(1, 6)]
        and mp4["cpil"] is False
        and mp4["tmpo"] == [96]
    )
    assert bytes(mp4["covr"][0]) == made.BLUE and mp4[
        "----:com.apple.iTunes:MusicBrainz Album Id"
    ] == [made.ID["release"].encode()]
    shown = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=title,album_artist", "-of", "csv=p=0", target],
                           capture_output=True, text=True).stdout  # fmt: skip
    assert "Salt and Rope 1" in shown and made.LANTERNS in shown


def test_what_no_column_has_is_kept(tmp_path: Path, bare: dict[str, Path]) -> None:
    source = Raw("named")
    for name, value in (
        ("TITLE", "Salt"),
        ("MOOD", "wide"),
        ("BPM", "96.5"),
        ("TRACKNUMBER", "A1"),
        ("DATE", "1981"),
        ("YEAR", "1982"),
        ("ENCODER", "x"),
    ):
        source.add(name, value)
    target, there = carried(source, "m4a", bare, tmp_path)
    assert (
        there.values["----:mood"] == ["wide"]
        and there.values["----:tracknumber"] == ["A1"]
        and there.values["----:year"] == ["1982"]
    )
    assert tags.make(there, "x").values["cx_bpm"] == 96.5 and "----:encoder" not in there.values
    _target, again = carried(there, "flac", bare, tmp_path)
    assert again.values["mood"] == ["wide"] and again.values["date"] == ["1981"]


def test_a_tag_too_large_for_flac_is_left_out(tmp_path: Path, bare: dict[str, Path]) -> None:
    source = Raw("named")
    source.add("TITLE", "Salt")
    source.add("COMMENT", "x" * carry.LARGEST)
    source.pictures.append((3, b"\xff\xd8" + bytes(carry.LARGEST)))
    _target, there = carried(source, "flac", bare, tmp_path)
    assert there.values == {"title": ["Salt"]} and not there.pictures
