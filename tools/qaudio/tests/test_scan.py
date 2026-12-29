"""A scan keeps the vault in step with its files, and files what waited for better tags."""

from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path
from typing import Iterator

import pytest
from audio_family import SAND

from qaudio import about, config, covers, importer, names, scan, telling
from qaudio.lookup import found
from qaudio.vault import Vault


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


# --- Spoken word ---


def shows(vault: Vault) -> dict[str, str]:
    """Whose each episode is, by its place."""
    return dict(
        vault.database.execute(
            "SELECT file_path, name FROM cx_recording JOIN cx_name ON name_id = show_id"
        )
    )


def test_an_episode_without_a_tag_is_its_folders_and_stays_so(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    song(tmp_path / "from/OTR/Harbour Watch/1942/HW 42-06-17 The Last Boat.mp3", "a")
    song(tmp_path / "from/OTR/Harbour Watch/The Lamp.mp3", "b")
    song(tmp_path / "from/OTR/lost.mp3", "c", TPE1="Old Time Radio")
    with Vault.create(tmp_path / "v", "spoken") as vault:
        importer.take_in(vault, tmp_path / "from/OTR")
        there = {
            "Harbour Watch/1942/1942-06-17 The Last Boat.mp3": "Harbour Watch",
            "Harbour Watch/Undated/The Lamp.mp3": "Harbour Watch",
        }
        assert shows(vault) == there
        assert (vault.root / "Unsorted/lost.mp3").is_file()
        vault.database.execute("UPDATE cx_recording SET reader_version = 1")
        assert len(scan.scan(vault).again) == 3 and shows(vault) == there


def test_a_show_that_is_brought_by_itself(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    song(tmp_path / "from/Harbour Watch/The Lamp.mp3", "a")
    with Vault.create(tmp_path / "v", "spoken") as vault:
        importer.take_in(vault, tmp_path / "from/Harbour Watch")
        assert list(shows(vault)) == ["Harbour Watch/Undated/The Lamp.mp3"]


def test_only_a_vault_for_spoken_word_is_read_again(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    """One made before a show was who it is by."""
    for purpose, again in (("spoken", 1), ("music", 0)):
        song(tmp_path / purpose / "a.mp3", purpose, TPE1="Harbour Watch", TALB="Mystery Hour", TIT2="The Lamp")  # fmt: skip
        with Vault.create(tmp_path / f"of {purpose}", purpose) as vault:
            importer.take_in(vault, tmp_path / purpose)
            before = paths(vault)
            vault.database.execute("UPDATE cx_recording SET reader_version = 1")
            assert len(scan.scan(vault).again) == again
            assert paths(vault) == before and not scan.scan(vault).again


OLD = "Mystery Hour"  # the album, and so the show of an episode before it was its artist


@pytest.fixture
def before(tmp_path: Path, song) -> Iterator[Vault]:  # type: ignore[no-untyped-def]
    """A vault as qaudio made it when the album came first: three episodes of two artists in the folder of one album."""
    for name, artist, date in (("The Lamp", "Harbour Watch", "1942-06-17"), ("Fog", "Harbour Watch", "1943"), ("Salt", "Night Post", "1947")):  # fmt: skip
        song(tmp_path / f"from/{name}.mp3", name, TPE1=artist, TALB=OLD, TIT2=name, TDRC=date)
    with Vault.create(tmp_path / "v", "spoken") as vault:
        importer.take_in(vault, tmp_path / "from")
        for sound, path in paths(vault).items():
            old = Path(OLD, *Path(path).parts[1:]).as_posix()
            (vault.root / old).parent.mkdir(parents=True, exist_ok=True)
            (vault.root / path).rename(vault.root / old)
            (vault.root / path).parent.rmdir()
            vault.database.execute("UPDATE cx_recording SET file_path = ?, reader_version = 2 WHERE sound_sha256 = ?", (old, sound))  # fmt: skip
        for name in ("Harbour Watch", "Night Post"):
            (vault.root / name).rmdir()
        vault.database.commit()
        yield vault


def test_what_was_filed_by_its_album_goes_to_its_artist(before: Vault) -> None:
    (before.root / OLD / "1942" / ".DS_Store").write_bytes(b"")
    (before.root / OLD / ".DS_Store").write_bytes(b"")
    report = scan.scan(before)
    assert set(paths(before).values()) == {
        "Harbour Watch/1942/1942-06-17 The Lamp.mp3",
        "Harbour Watch/1943/1943 Fog.mp3",
        "Night Post/1947/1947 Salt.mp3",
    }
    assert len(report.filed) == len(report.regrouped) == 3
    told = telling.scanned(report, before.purpose)
    assert "3 episodes moved into the folder of their show." in told and "Unsorted" not in told
    assert not (before.root / OLD).exists()  # (nothing was left in it)
    assert not scan.scan(before)


def test_an_episode_whose_artist_was_corrected(before: Vault, song) -> None:  # type: ignore[no-untyped-def]
    scan.scan(before)
    song(before.root / "Night Post/1947/1947 Salt.mp3", "Salt", TPE1="Doctor Quill", TIT2="Salt", TDRC="1947")  # fmt: skip
    scan.scan(before)
    assert "Doctor Quill/1947/1947 Salt.mp3" in paths(before).values()
    assert not (before.root / "Night Post").exists()


def test_what_a_person_put_elsewhere_stays_there(before: Vault, song) -> None:  # type: ignore[no-untyped-def]
    """Only a folder that has the name of what was its show is left for another."""
    (before.root / OLD).rename(before.root / "For the car")
    scan.scan(before)
    mine = {path for path in paths(before).values() if path.startswith("For the car/")}
    assert len(mine) == 3
    before.database.execute("UPDATE cx_recording SET reader_version = 2")
    song(before.root / OLD / "New.mp3", "New", TPE1="Harbour Watch", TALB=OLD, TIT2="New")
    scan.scan(before)
    assert set(paths(before).values()) == mine | {f"{OLD}/New.mp3"}  # (put there by hand just now)


@pytest.mark.parametrize("setting", ["file_unsorted", "in_place"])
def test_none_is_moved_where_none_is_to_be(before: Vault, setting: str) -> None:
    was = paths(before)
    before.config = replace(before.config, **{setting: setting == "in_place"})
    assert len(scan.scan(before).again) == 3 and paths(before) == was


def test_the_picture_goes_with_them(before: Vault, tmp_path: Path) -> None:
    shutil.rmtree(before.root / OLD / "1947")
    (before.root / OLD / "show.jpg").write_bytes(SAND)
    (before.root / OLD / "Read me.txt").write_text("Mine.")
    scan.scan(before)
    assert (before.root / "Harbour Watch/show.jpg").read_bytes() == SAND
    shown = "SELECT name, picture FROM cx_portrait JOIN cx_name USING (name_id)"
    assert before.database.execute(shown).fetchall() == [("Harbour Watch", covers.mark(SAND))]
    # What else a person put there stays.
    assert [one.name for one in (before.root / OLD).iterdir()] == ["Read me.txt"]


def test_a_picture_stays_when_they_go_to_several(before: Vault) -> None:
    (before.root / OLD / "show.jpg").write_bytes(SAND)
    scan.scan(before)
    assert [one.name for one in (before.root / OLD).iterdir()] == ["show.jpg"]


@pytest.mark.parametrize("notes", ["", "Heard with Ana."])
def test_what_was_looked_up_about_the_old_name(before: Vault, notes: str) -> None:
    """qaudio's own text and picture of someone else go, as it asks about the show anew. What a person wrote stays."""
    fields = {"show": OLD, "began": 1941}
    text = "A radio series."
    show = before.root / OLD / "show.jpg"
    show.write_bytes(SAND)
    file = before.root / OLD / about.FILE
    file.write_text(
        f"---\nshow: {OLD}\nbegan: 1941\n---\n\n# {OLD}\n\n{text}\n\n## Notes\n\n{notes}\n"
    )
    written = {"fields": fields, "text": text, "stamp": "x", "picture": covers.mark(SAND)}
    found.save(before, {"version": found.VERSION, "kind": "show", "key": names.key(OLD), "name": OLD, "state": "found", "asked_at": "2026-12-28", "written": written})  # fmt: skip
    report = scan.scan(before)
    assert not show.exists() and file.exists() == bool(notes)
    assert [path for path, _why in report.failed] == ([f"{OLD}/about.md"] if notes else [])
    assert len(paths(before)) == 3 and not list((before.root / "about").glob("*"))


def test_an_episode_is_in_the_folder_of_its_own_year(tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]
    for name, date in (("a", "1950-01-10"), ("b", "1951-02-03"), ("c", "1951-04-13"), ("d", None)):
        when = {"TDRC": date} if date else {}
        song(tmp_path / f"from/{name}.mp3", name, TPE1="Harbour Watch", TALB="Box 3", TIT2=name.upper(), **when)  # fmt: skip
    with Vault.create(tmp_path / "v", "spoken") as vault:
        importer.take_in(vault, tmp_path / "from")
        assert sorted(shows(vault)) == [
            "Harbour Watch/1950/1950-01-10 A.mp3",
            "Harbour Watch/1951/1951-02-03 B.mp3",
            "Harbour Watch/1951/1951-04-13 C.mp3",
            "Harbour Watch/Undated/D.mp3",
        ]
