"""The made-up sounds themselves: the same on every run, and nobody's."""

from __future__ import annotations

import hashlib
from pathlib import Path

import large_vault
import tinytag
from audio_family import FAILS, MUSIC, OTHERS, RADIO, Family, build

from qaudio.vault import Vault


def prints(family: Family) -> dict[str, str]:
    return {
        path.relative_to(family.root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in family.root.rglob("*")
        if path.is_file()
    }


def test_they_are_the_same_on_every_run(family: Family, tmp_path: Path) -> None:
    assert prints(build(tmp_path)) == prints(family)


def test_every_file_has_its_place_or_a_reason(family: Family) -> None:
    for folder, files in ((family.music, MUSIC), (family.radio, RADIO)):
        there = {
            path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()
        }
        assert {made.path for made in files} <= there
        assert all((made.place is None) != (made.left is None) for made in files)
        places = [made.place for made in files if made.place]
        assert len(places) == len(set(places))
    assert set(FAILS) <= set(OTHERS)


def test_every_kind_of_tag_is_among_them(family: Family) -> None:
    starts = {(family.music / made.path).read_bytes()[:4] for made in MUSIC}
    assert {b"ID3\x02", b"ID3\x03", b"ID3\x04", b"fLaC", b"OggS", b"RIFF", b"FORM"} <= starts
    said = tinytag.TinyTag.get(family.music / "All There Is/1.mp3")
    assert (said.title, said.album, said.other["artist"]) == (
        "Salt and Rope 1",
        "All There Is",
        ["Ana Reis"],
    )


def test_a_large_vault_can_be_made_of_any_size(tmp_path: Path) -> None:
    folder = large_vault.build(tmp_path, recordings=600, artists=40)
    with Vault.open(folder, read_only=True) as vault:
        counted = {
            table: vault.database.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in ("cx_recording", "cx_name", "cx_release", "cx_credit", "cx_listening")
        }
        paths = [path for (path,) in vault.database.execute("SELECT file_path FROM cx_recording")]
        assert not vault.database.execute("PRAGMA foreign_key_check").fetchall()
    assert (
        counted["cx_recording"] == 600 and counted["cx_name"] == 60 and counted["cx_release"] > 40
    )
    assert all((folder / path).is_file() for path in paths)
