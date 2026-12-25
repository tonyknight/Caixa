"""A scan keeps the vault in step with its files, and files what waited for better tags."""

from __future__ import annotations

from pathlib import Path

import pytest

from audio_family import Family, F, X, by_id3
from qaudio import config, importer, scan, telling
from qaudio.vault import Vault


@pytest.fixture
def song(family: Family):  # type: ignore[no-untyped-def]
    base = (family.music / "Loose" / "recording 14.mp3").read_bytes()

    def make(path: Path, sound: str, **said: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base[:-40] + sound.encode().ljust(40, b"."))
        by_id3(
            *(
                X(name[2:], value) if name.startswith("x_") else F(name, value)
                for name, value in said.items()
            )
        )(path)
        return path

    return make


def paths(vault: Vault) -> dict[str, str]:
    """Where each recording is, by its sound; and it is there."""
    found = dict(
        vault.database.execute(
            "SELECT sound_sha256, file_path FROM cx_recording WHERE missing_since IS NULL"
        )
    )
    there = {path.relative_to(vault.root).as_posix() for path in vault.root.rglob("*.mp3")}
    assert set(found.values()) == there
    return found


def test_what_was_unsorted_is_filed_once_it_says_who_it_is(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    song(tmp_path / "from" / "a.mp3", "a")
    song(tmp_path / "from" / "b.mp3", "b", TALB="Rain", TIT2="Salt")
    song(
        tmp_path / "from" / "c.mp3",
        "c",
        TPE1="Ana Reis",
        TALB="Fog",
        TIT2="Anchor",
        TRCK="1",
        TDRC="1976",
    )
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, tmp_path / "from")
        before = paths(vault)
        assert set(before.values()) == {
            "Unsorted/a.mp3",
            "Unsorted/Rain/Salt.mp3",
            "Ana Reis/1976 Fog/01 Anchor.mp3",
        }
        a = vault.root / "Unsorted" / "a.mp3"
        song(a, "a", TPE1="Ana Reis", TALB="Fog", TIT2="Quay", TRCK="2")
        song(
            vault.root / "Unsorted" / "Rain" / "Salt.mp3", "b", TALB="Rain", TIT2="Salt and Rope"
        )  # still nobody's
        song(
            vault.root / "Ana Reis" / "1976 Fog" / "01 Anchor.mp3",
            "c",
            TPE1="Rui Prado",
            TALB="Tide",
            TIT2="Anchor",
        )  # where it is, it stays
        song(
            vault.root / "Unsorted" / "New" / "d.mp3", "d", TPE1="Rui Prado", TIT2="Beacon"
        )  # put there by hand
        song(vault.root / "Unsorted" / "e.mp3", "e")
        report = scan.scan(vault)
        assert set(paths(vault).values()) == {
            "Ana Reis/1976 Fog/02 Quay.mp3", "Unsorted/Rain/Salt.mp3", "Ana Reis/1976 Fog/01 Anchor.mp3", "Rui Prado/Beacon.mp3", "Unsorted/e.mp3",
        }  # fmt: skip
        assert {old for old, _new in report.filed} == {
            "Unsorted/a.mp3",
            "Unsorted/New/d.mp3",
        } and len(report.changed) == 3 == len(report.added) + 1
        assert not (vault.root / "Unsorted" / "New").exists() and set(before) < set(paths(vault))
        assert "2 songs out of Unsorted" in telling.scanned(report, vault.purpose)
        assert not scan.scan(vault)
        songs = "".join(path.read_text("utf-8") for path in (vault.page / "data").rglob("*.js"))
        assert "Beacon" in songs and "Unsorted/New" not in songs


def test_unless_it_is_not_to(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    song(tmp_path / "from" / "a.mp3", "a")
    with Vault.create(tmp_path / "v", file_unsorted=False) as vault:
        importer.take_in(vault, tmp_path / "from")
        song(vault.root / "Unsorted" / "a.mp3", "a", TPE1="Ana Reis")
        assert not scan.scan(vault).filed and set(paths(vault).values()) == {"Unsorted/a.mp3"}
        assert not config.read(vault.folder / config.FILE).file_unsorted


def test_an_episode_whose_day_is_known_now(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    song(
        tmp_path / "from" / "The Last Boat.mp3", "a", TALB="The Harbour Watch", TIT2="The Last Boat"
    )
    with Vault.create(tmp_path / "v", "spoken") as vault:
        importer.take_in(vault, tmp_path / "from")
        [path] = paths(vault).values()
        assert path == "The Harbour Watch/Undated/The Last Boat.mp3"
        song(
            vault.root / path,
            "a",
            TALB="The Harbour Watch",
            TIT2="The Last Boat",
            TDRC="1942-06-17",
        )
        scan.scan(vault)
        assert list(paths(vault).values()) == [
            "The Harbour Watch/1942/1942-06-17 The Last Boat.mp3"
        ]
        assert not (vault.root / "The Harbour Watch" / "Undated").exists()


def test_the_name_may_be_taken(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    song(tmp_path / "from" / "a.mp3", "a", TPE1="Ana Reis", TIT2="Salt")
    song(tmp_path / "from" / "b.mp3", "b")
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, tmp_path / "from")
        song(vault.root / "Unsorted" / "b.mp3", "b", TPE1="Ana Reis", TIT2="SALT")
        scan.scan(vault)
        assert len(paths(vault)) == 2 and "Ana Reis/SALT 2.mp3" in paths(vault).values()


def test_every_album_has_its_folder(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    def folders(vault: Vault) -> dict[str, str | None]:
        return dict(vault.database.execute("SELECT cx_album, folder FROM cx_release"))

    lies = tmp_path / "lies"
    for place, album in (
        ("Ana/Fog/CD 1/a", "Fog"),
        ("Ana/Fog/CD 2/b", "Fog"),
        ("Mixed/c", "Salt"),
        ("Mixed/d", "Tide"),
        ("e", "Rain"),
        ("X/f", "Rope"),
        ("Y/g", "Rope"),
    ):
        song(lies / f"{place}.mp3", place, TPE1="Ana Reis", TALB=album)
    with Vault.create(lies, in_place=True) as vault:
        scan.scan(vault)
        assert folders(vault) == {
            "Fog": "Ana/Fog",
            "Salt": None,
            "Tide": None,
            "Rain": None,
            "Rope": None,
        }
        (lies / "Ana").rename(lies / "Reis")
        scan.scan(vault)
        assert folders(vault)["Fog"] == "Reis/Fog"
