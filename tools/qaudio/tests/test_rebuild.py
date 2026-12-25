"""A database that is lost is made again from the files, and is the same."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
from mutagen.id3 import ID3, TIT2, TRCK

import audio_family as made
from audio_family import Family
from qaudio import answers, arrivals, cli, ffmpeg, importer, loudness, scan
from qaudio.answers import Answers
from qaudio.rebuild import rebuild
from qaudio.vault import Vault
from test_importer import contents, rows

LINKED = [
    "SELECT file_path, import_uuid, added_at, how, source, cover, cover_in_file FROM cx_recording LEFT JOIN cx_import USING (import_id) ORDER BY 1",
    "SELECT import_uuid, started_at, finished_at, how, source, recordings_added FROM cx_import ORDER BY 1",
    "SELECT release_key, cover, folder, cx_label, cx_release_type, musicbrainz_release_id, musicbrainz_release_group_id, loudness_lufs FROM cx_release ORDER BY 1",
    "SELECT * FROM cx_picture ORDER BY 1",
    "SELECT file_path, genre FROM cx_recording JOIN cx_recording_genre USING (recording_id) JOIN cx_genre USING (genre_id) ORDER BY 1, 2",
    "SELECT file_path, field, source_tag FROM cx_recording JOIN cx_value_source USING (recording_id) ORDER BY 1, 2",
    "SELECT file_path, field, source_tag, losing_value FROM cx_recording JOIN cx_value_conflict USING (recording_id) ORDER BY 1, 2, 3",
    "SELECT file_path, lyrics FROM cx_recording JOIN cx_lyrics USING (recording_id) ORDER BY 1",
    "SELECT file_path, name FROM cx_recording JOIN cx_name ON name_id = show_id ORDER BY 1",
    "SELECT name, link FROM cx_name ORDER BY 1",
]  # fmt: skip


def everything(root: Path) -> list[Any]:
    with Vault.open(root, read_only=True) as vault:
        return rows(vault) + [vault.database.execute(one).fetchall() for one in LINKED]


def a_vault(root: Path, family: Family, purpose: str) -> None:
    source = family.music if purpose == "music" else family.radio
    with Vault.create(root, purpose) as vault:
        importer.take_in(vault, source / "Night Ferry" if purpose == "music" else source)
        if purpose == "music":
            importer.take_in(vault, source)
        answers.write(
            vault.folder / answers.FILE,
            Answers(same={"Ana M. Reis": ["Ana Reis"]}, links={"Ana Reis": "a.html"}),
        )
        scan.scan(vault)
        if ffmpeg.tool():
            loudness.keep(vault, workers=2)


def test_a_number_that_only_the_first_name_had_stays(tmp_path: Path, family: Family) -> None:
    root = tmp_path / "v"
    a_vault(root, family, "spoken")  # "… Cold Water (ep 31)", which is named by its date now
    path = "The Harbour Watch/1943/1943-01-12 Cold Water.mp3"

    def number() -> Any:
        with Vault.open(root) as vault:
            scan.scan(vault)
            [said] = vault.database.execute(
                "SELECT cx_track_number, cx_title FROM cx_recording WHERE file_path = ?", (path,)
            )
            return said

    assert number() == (31, "Cold Water")
    tags = ID3(root / path)
    tags.add(TIT2(3, "Colder Water"))
    tags.save()
    assert number() == (31, "Colder Water")
    rebuild(root)
    assert number() == (31, "Colder Water")
    tags.add(TRCK(3, "32"))
    tags.save()
    assert number() == (32, "Colder Water")  # a tag says more


@pytest.mark.parametrize("purpose", ["music", "spoken"])
def test_after_losing_the_database_everything_is_as_before(
    tmp_path: Path, family: Family, purpose: str
) -> None:
    root = tmp_path / "v"
    a_vault(root, family, purpose)
    before, files, page = (
        everything(root),
        contents(root),
        (root / ".qaudio" / "page" / "data" / "albums.js").read_text("utf-8"),
    )
    report = rebuild(root, workers=2)  # it is still there: also how loud everything is
    assert not report.failed or purpose == "music"
    assert everything(root) == before and contents(root) == files
    assert (root / ".qaudio" / "page" / "data" / "albums.js").read_text("utf-8").count(
        "["
    ) == page.count("[")
    for path in (root / ".qaudio" / "data").iterdir():
        path.unlink()
    assert cli.main(["rebuild", str(root), "--workers", "2"]) == 0
    assert everything(root) == before and contents(root) == files
    with Vault.open(root) as vault:
        assert not scan.scan(vault)
        assert not list(vault.folder.glob("data/*.new.db*")) and not list(
            vault.folder.glob("data/*.old.db*")
        )


def test_what_was_converted_is_still_known_and_comes_only_once(
    tmp_path: Path, family: Family
) -> None:
    if ffmpeg.tool() is None:
        pytest.skip("needs FFmpeg")
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, family.music)
        asked = "SELECT file_path, converted_from, source_sound_sha256 FROM cx_recording WHERE converted_from IS NOT NULL ORDER BY 1"
        was = vault.database.execute(asked).fetchall()
        path = vault.root / next(path for path, *_ in was if path.endswith(".flac"))
        with path.open("r+b") as file:  # as another program does that corrects a tag
            data = file.read()
            at = data.index(b"reference") if b"reference" in data else 60
            file.seek(at)
            file.write(data[at : at + 1])
        from mutagen.flac import FLAC

        song = FLAC(path)
        song["COMMENT"] = "corrected"
        song.save()
        assert len(scan.scan(vault).changed) == 1
        assert was and vault.database.execute(asked).fetchall() == was
    rebuild(tmp_path / "v", workers=2)
    with Vault.open(tmp_path / "v") as vault:
        assert vault.database.execute(asked).fetchall() == was
        assert not importer.take_in(vault, family.music).of("transferred")


def test_stopped_it_leaves_what_there_was(tmp_path: Path, family: Family) -> None:
    root = tmp_path / "v"
    a_vault(root, family, "spoken")
    before = everything(root)
    seen: list[int] = []
    report = rebuild(
        root,
        workers=1,
        progress=lambda what, total, done, name: seen.append(done),
        cancelled=lambda: bool(seen),
    )
    assert report.stopped and everything(root) == before


def test_without_its_files_it_does_not_begin(tmp_path: Path, family: Family) -> None:
    root = tmp_path / "v"
    a_vault(root, family, "spoken")
    before = everything(root)
    for path in root.iterdir():
        if path.name != ".qaudio" and path.is_dir():
            shutil.move(path, tmp_path / path.name)
    with pytest.raises(Exception, match="Is its disk there"):
        rebuild(root)
    assert everything(root) == before


def test_copies_that_browsers_can_play_are_not_made_again(
    tmp_path: Path, own_family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    if ffmpeg.tool() is None:
        pytest.skip("needs FFmpeg")
    with Vault.create(own_family.music, in_place=True) as vault:
        assert scan.scan(vault).copies.made
        copies = {path.name: path.stat().st_mtime_ns for path in vault.playable.iterdir()}
        asked = "SELECT file_path, playable_path FROM cx_recording ORDER BY 1"
        before = vault.database.execute(asked).fetchall()
    assert not rebuild(own_family.music).copies.made
    with Vault.open(own_family.music) as vault:
        assert vault.database.execute(asked).fetchall() == before
        assert {path.name: path.stat().st_mtime_ns for path in vault.playable.iterdir()} == copies


def test_a_line_cut_off_is_no_harm(tmp_path: Path, family: Family) -> None:
    with Vault.create(tmp_path / "v", "spoken") as vault:
        importer.take_in(vault, family.radio)
        path = vault.folder / arrivals.FILE
        whole = arrivals.read(vault.folder)
        many = len([one for one in made.RADIO if not one.left])
        assert len(whole.sounds) == many and len(whole.imports) == 1
        path.write_bytes(path.read_bytes()[:-30])
        assert len(arrivals.read(vault.folder).sounds) == many - 1
        arrivals.keep(vault.database, vault.folder)
        assert arrivals.read(vault.folder) == whole
        before = path.read_bytes()
        arrivals.keep(vault.database, vault.folder)
        assert path.read_bytes() == before
