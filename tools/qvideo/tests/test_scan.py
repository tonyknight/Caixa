"""Keeping a vault in step with its files: what was renamed, moved, added, taken away, corrected; a folder used where it lies; and names.yaml."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

import pytest
import video_family as made
from inside_vaults import contents, rows
from inside_vaults import read
from video_family import Family

from qvideo import answers, arrivals, importer, reading, scan, stills, telling
from qvideo.answers import Answers
from qvideo.errors import QvideoError
from qvideo.vault import Vault


@pytest.fixture
def home(tmp_path: Path, family: Family) -> Any:
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, family.home, workers=2)
        yield vault


@pytest.fixture
def music(tmp_path: Path, family: Family) -> Any:
    with Vault.create(tmp_path / "v", "entertainment") as vault:
        importer.take_in(vault, family.music, workers=2)
        yield vault


def video(vault: Vault, path: str, what: str = "video_id") -> Any:
    found = vault.database.execute(f"SELECT {what} FROM cx_video WHERE file_path = ?", (path,)).fetchone()  # fmt: skip
    return found if found is None or "," in what else found[0]


def tags(vault: Vault, path: str) -> list[str]:
    return [tag for (tag,) in vault.database.execute(
        "SELECT v.spelling FROM cx_video_tag v JOIN cx_video USING (video_id) WHERE file_path = ? ORDER BY position", (path,))]  # fmt: skip


def artists(vault: Vault, path: str) -> list[str]:
    return [name for (name,) in vault.database.execute(
        "SELECT name FROM cx_credit JOIN cx_name USING (name_id) JOIN cx_video USING (video_id) WHERE file_path = ? AND role = 'artist'", (path,))]  # fmt: skip


def rename(vault: Vault, old: str, new: str) -> None:
    (vault.root / new).parent.mkdir(parents=True, exist_ok=True)
    (vault.root / old).rename(vault.root / new)


@pytest.mark.parametrize("which", ["home", "music"])
def test_a_scan_that_finds_nothing_new_writes_nothing(
    tmp_path: Path, family: Family, which: str
) -> None:
    with Vault.create(tmp_path / "v", {"music": "entertainment"}.get(which, "home")) as vault:
        importer.take_in(vault, getattr(family, which), workers=2)
        stills.keep(vault)
        before, files = rows(vault), contents(vault.root)
        page = {path: path.stat().st_mtime_ns for path in vault.page.rglob("*") if path.is_file()}
        report = scan.scan(vault, workers=2)
        assert not report and not report.failed and not report.left
        assert telling.scanned(report, vault.purpose).startswith("Nothing has changed.")
        assert rows(vault) == before and contents(vault.root) == files
        assert page == {path: path.stat().st_mtime_ns for path in vault.page.rglob("*") if path.is_file()}  # fmt: skip
        # and when every file is read again, it says the same
        vault.database.execute("UPDATE cx_video SET reader_version = 0")
        report = scan.scan(vault, workers=2)
        assert len(report.again) == len(before[0]) and not report.moved and not report.filed
        assert rows(vault) == before and contents(vault.root) == files


def test_renamed_and_moved(home: Vault, monkeypatch: pytest.MonkeyPatch) -> None:
    old = "2004/(2004-07-04) 18-30-05 [Ana Cruz].mp4"
    number, film = video(home, old, "video_id, film_sha256")
    home.database.execute(
        "INSERT INTO cx_listening (film_sha256, plays, stars) VALUES (?, 3, 4)", (film,)
    )
    home.database.commit()

    def not_read(*given: Any) -> None:
        raise AssertionError("it was read whole")

    monkeypatch.setattr(reading, "know_films", not_read)
    new = "2004/(2004-07-05) 18-30-05 [Teo Cruz] The pier.mp4"
    rename(home, old, new)
    rename(home, "Undated/party.wmv", "2010/party.wmv")
    rename(home, "2011/boat.mov", "2011/ours.mov")  # what lies beside it is not renamed with it
    report = scan.scan(home, workers=2)
    assert sorted(report.moved) == sorted([(old, new), ("Undated/party.wmv", "2010/party.wmv"), ("2011/boat.mov", "2011/ours.mov")])  # fmt: skip
    assert not report.added and not report.missing and not report.filed
    # the same video, with another day, tag and title; and nothing moved it
    assert video(home, new, "video_id, cx_date, cx_title") == (number, "2004-07-05", "The pier")
    assert tags(home, new) == ["Teo Cruz"]
    assert home.database.execute("SELECT plays, stars FROM cx_video_overview WHERE file_path = ?", (new,)).fetchone() == (3, 4)  # fmt: skip
    # its owner put it into a year
    assert video(home, "2010/party.wmv", "cx_date") == "2010"
    assert video(home, "2011/ours.mov", "beside") == "[]"
    assert "moved or renamed" in telling.scanned(report, home.purpose)
    assert read(home, "manifest")["count"] == 19


def test_what_waits_is_filed_and_nothing_else(home: Vault) -> None:
    (home.root / "Undated/clip 2.srt").write_bytes(b"words")
    rename(home, "Undated/clip 2.mp4", "Undated/(2012-05-01) [Lake House].mp4")
    rename(home, "Undated/clip 2.srt", "Undated/(2012-05-01) [Lake House].srt")
    rename(home, "1994/tape 3.avi", "1994/(1999) tape 3.avi")
    report = scan.scan(home, workers=2)
    there = "2012/(2012-05-01) [Lake House].mp4"
    assert report.filed == [("Undated/(2012-05-01) [Lake House].mp4", there)]
    assert (home.root / there).with_suffix(".srt").read_bytes() == b"words"
    assert video(home, there, "beside") == '["2012/(2012-05-01) [Lake House].srt"]'
    assert video(home, "1994/(1999) tape 3.avi", "cx_date") == "1999"  # and it stays where it is
    assert not scan.scan(home)

    # not when the settings say so
    text = (home.folder / "vault.yaml").read_text("utf-8")
    assert "file_unsorted: true" in text
    home.config = type(home.config)(**{**vars(home.config), "file_unsorted": False})
    rename(home, "Undated/clip.mp4", "Undated/(2013) clip.mp4")
    assert not scan.scan(home).filed
    assert video(home, "Undated/(2013) clip.mp4", "cx_date") == "2013"


def test_the_folder_in_which_its_owner_puts_a_file_counts(music: Vault) -> None:
    before = artists(music, "Marta Quill/rehearsal.mp4")
    rename(music, "Unsorted/loose.avi", "Rui Prado/loose.avi")
    rename(music, "Marta Quill/rehearsal.mp4", "Kettle & Flint/rehearsal.mp4")
    rename(music, "Rui Prado/[Rui Prado] [1999] [2004].mp4", "Marta Quill/[Rui Prado] [1999] [2004].mp4")  # fmt: skip
    scan.scan(music)
    assert before == ["Marta Quill"]
    assert artists(music, "Rui Prado/loose.avi") == ["Rui Prado"]
    assert artists(music, "Kettle & Flint/rehearsal.mp4") == ["Kettle & Flint"]
    assert artists(music, "Marta Quill/[Rui Prado] [1999] [2004].mp4") == ["Rui Prado"]  # its name does more  # fmt: skip
    held = rows(music)
    music.database.execute("UPDATE cx_video SET reader_version = 0")
    scan.scan(music)
    assert rows(music) == held


def test_added_changed_missing_and_there_again(home: Vault, own_family: Family) -> None:
    new = own_family.music / made.MUSIC[1].path
    shutil.copy2(new, home.root / "2004" / "(2004-08) [Rui Prado].mp4")
    (home.root / "2004/Thumbs.db").write_bytes(b"x")
    clip = home.root / "Undated/clip.mp4"
    away = home.root.parent / "away.mp4"
    clip.rename(away)
    regatta = home.root / "2010/regatta.mp4"
    number = video(home, "2010/regatta.mp4")
    made.tags(XMP_PersonInImage=["Teo Cruz"], XMP_Subject=["sailing"])(regatta)
    (home.root / "2011/boat.xmp").write_text(made.SIDECAR.replace("Rui Prado", "Ana Cruz"), "utf-8")
    report = scan.scan(home, workers=2)
    assert report.added == ["2004/(2004-08) [Rui Prado].mp4"]
    assert report.changed == ["2010/regatta.mp4", "2011/boat.mov"]
    assert report.missing == ["Undated/clip.mp4"]
    assert video(home, "2010/regatta.mp4") == number and tags(home, "2010/regatta.mp4") == ["Teo Cruz", "Ana Cruz", "sailing"]  # fmt: skip
    assert tags(home, "2011/boat.mov") == ["Ana Cruz"]
    assert read(home, "manifest")["count"] == 19
    kept = video(home, "Undated/clip.mp4")
    assert not scan.scan(home)
    away.rename(clip)
    report = scan.scan(home)
    assert report.found_again == ["Undated/clip.mp4"] and video(home, "Undated/clip.mp4") == kept
    how = home.database.execute("SELECT how, videos_added FROM cx_import ORDER BY import_id").fetchall()  # fmt: skip
    assert how == [("copy", 19), ("scan", 1)]


def test_a_missing_one_comes_back_with_an_import(home: Vault, family: Family) -> None:
    number = video(home, "Undated/party.wmv")
    (home.root / "Undated/party.wmv").unlink()
    scan.scan(home)
    result = importer.take_in(home, family.home)
    assert [one.destination for one in result.of("transferred")] == ["Undated/party.wmv"]
    assert video(home, "Undated/party.wmv", "video_id, missing_since") == (number, None)


def test_nothing_is_forgotten_when_the_disk_is_missing(home: Vault) -> None:
    held = rows(home)
    for one in list(home.root.iterdir()):
        if one.name not in (".qvideo", "index.html"):
            one.rename(home.root.parent / one.name)
    with pytest.raises(QvideoError, match="19 videos should be. Is its disk there"):
        scan.scan(home)
    assert rows(home) == held


def test_a_folder_used_where_it_lies(
    tmp_path: Path, own_family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = own_family.home
    before = contents(root)
    with Vault.create(root, in_place=True) as vault:
        report = scan.scan(vault, workers=2)
        assert contents(root) == before
        there = {one.path for one in made.HOME if one.place or one.left == "there already"}
        assert set(report.added) == there  # also what is there twice
        assert report.left == [("phone/IMG_2001.MOV", "part of the photo IMG_2001.JPG")]
        assert vault.database.execute("SELECT how, videos_added FROM cx_import").fetchall() == [("in place", len(there))]  # fmt: skip
        for one in made.HOME:
            if one.place:
                assert video(vault, one.path, "cx_date") == one.gives.get("date"), one.path
        # nothing is opened again
        monkeypatch.setattr(reading, "look", None)
        assert not scan.scan(vault, workers=2)
        monkeypatch.undo()
        # without its photo the clip is a video of its own
        (root / "phone/IMG_2001.JPG").unlink()
        assert scan.scan(vault).added == ["phone/IMG_2001.MOV"]
        # and what is in another folder now says so
        rename(vault, "clip.mp4", "1987/clip.mp4")
        assert scan.scan(vault).moved == [("clip.mp4", "1987/clip.mp4")]
        assert video(vault, "1987/clip.mp4", "cx_date") == "1987"


def test_names_yaml_is_followed(music: Vault) -> None:
    path = music.folder / answers.FILE
    both = "The Paper Lanterns & Rui Prado/[The Paper Lanterns & Rui Prado] [Harbour Lights] [1985] [Live].mp4"  # fmt: skip
    held = rows(music)
    answers.write(
        path,
        Answers(
            same={"Marta Q.": ["Marta Quill"]},
            several={"The Paper Lanterns & Rui Prado": ["The Paper Lanterns", "Rui Prado"]},
            links={"Marta Quill": ["https://example.com/marta"]},
        ),
    )
    report = scan.scan(music)
    # (the seven of hers, the one of both, and all others of those two: they may be another's now)
    assert set(report.again) >= {both, "Marta Quill/rehearsal.mp4"} and len(report.again) == 11
    assert artists(music, both) == ["The Paper Lanterns", "Rui Prado"]
    assert artists(music, "Marta Quill/bought.m4v") == ["Marta Q."]
    said = music.database.execute("SELECT name, link FROM cx_name WHERE name_key = 'martaq'")
    assert said.fetchall() == [("Marta Q.", "https://example.com/marta")]
    assert not scan.scan(music) and not report.filed

    path.unlink()  # and back again
    scan.scan(music)
    assert rows(music) == held


def test_names_yaml_is_followed_by_an_import_too(music: Vault, family: Family) -> None:
    answers.write(music.folder / answers.FILE, Answers(same={"Marta Q.": ["Marta Quill"]}))
    importer.take_in(music, family.home / "clip.mp4")
    assert artists(music, "Marta Quill/bought.m4v") == ["Marta Q."]


def test_a_file_that_was_damaged(home: Vault) -> None:
    file = home.root / "Undated/clip.mp4"
    data = file.read_bytes()
    file.write_bytes(data[:2000])
    report = scan.scan(home)
    assert [path for path, _why in report.failed] == ["Undated/clip.mp4"] and not report.missing
    assert video(home, "Undated/clip.mp4", "read_error") is not None
    file.write_bytes(data)
    assert scan.scan(home).again == ["Undated/clip.mp4"]  # (it is what it was)
    assert video(home, "Undated/clip.mp4", "read_error") is None


def test_when_it_came_is_written_down(home: Vault) -> None:
    said = arrivals.read(home.folder)
    assert len(said.films) == 19 and len(said.imports) == 1
    shutil.copy2(home.root / "Undated/clip.mp4", home.root.parent / "x")
    os.truncate(home.folder / arrivals.FILE, (home.folder / arrivals.FILE).stat().st_size - 9)
    assert len(arrivals.read(home.folder).films) == 18
    scan.scan(home)
    assert len(arrivals.read(home.folder).films) == 19  # (what was cut off is written again)
