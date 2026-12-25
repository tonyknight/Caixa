"""Taking audio in: the family's folders and names, copies and moves, stopping, and a folder used where it lies."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import audio_family as made
import pytest
from audio_family import Family

from qaudio import importer, reading, scan, telling
from qaudio.errors import QaudioError
from qaudio.vault import Vault

CONVERTED = {
    "alac": "alac",
    "wav24": "wav",
    "aiff": "aiff",
    "wma": "wma",
    "vorbis": "vorbis",
    "opus": "opus",
    "wavpack": "wavpack",
    "adts": "aac",
}


BESIDE = "The Paper Lanterns/1976 Night Ferry/cover.jpg"  # lay beside the songs, and came with them


def contents(folder: Path) -> dict[str, str]:
    """Every file below a folder with its fingerprint and its date, but qaudio's own. (A playlist made of a list
    has no date to keep.)"""
    return {
        p.relative_to(
            folder
        ).as_posix(): f"{hashlib.sha256(p.read_bytes()).hexdigest()} {p.stat().st_mtime_ns if p.parent.name != 'Playlists' else ''}"
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.relative_to(folder).parts[0] not in (".qaudio", "index.html")
    }


LISTED = "Playlists/On the water.json"  # which was On the water.m3u8


def comes(one: made.Made) -> bool:
    return not one.left


def rows(vault: Vault) -> list[Any]:
    """Everything the database says that does not depend on when it was written."""
    ask = vault.database.execute
    columns = [f"cx_recording.{name}" for (name,) in ask("SELECT name FROM pragma_table_info('cx_recording')")
               if name not in ("recording_id", "import_id", "added_at", "last_seen_at", "release_id", "show_id", "loudness_measured_at")]  # fmt: skip
    return [
        ask(f"SELECT {', '.join(columns)}, release_key FROM cx_recording LEFT JOIN cx_release USING (release_id) ORDER BY file_path").fetchall(),
        ask("SELECT release_key, cx_album, cx_year, discs, folder, of_many_artists, name FROM cx_release LEFT JOIN cx_name USING (name_id) ORDER BY 1").fetchall(),
        ask("SELECT file_path, role, position, spelling, name FROM cx_credit JOIN cx_name USING (name_id) JOIN cx_recording USING (recording_id) ORDER BY 1, 2, 3").fetchall(),
        ask("SELECT name, sort_name, musicbrainz_id FROM cx_name ORDER BY name_key").fetchall(),
        ask("SELECT spelling, uses FROM cx_spelling ORDER BY 1").fetchall(),
    ]  # fmt: skip


def expect(vault: Vault, source: Path, family: list[made.Made], result: importer.Result) -> None:
    went = {one.source.relative_to(source.resolve()).as_posix(): one for one in result.outcomes}
    for one in family:
        if comes(one):
            assert went[one.path].outcome == "transferred", went[one.path]
            assert went[one.path].destination == one.place
        elif one.left == "duplicate":
            assert went[one.path].reason.startswith("duplicate of "), went[one.path]
            assert (vault.root / went[one.path].reason.removeprefix("duplicate of ")).is_file()
        else:
            assert went[one.path].reason == importer.PROTECTED
    places = {one.place for one in family if comes(one)}
    pictures = (
        {BESIDE}
        if BESIDE.rpartition("/")[0] in {one.rpartition("/")[0] for one in places}
        else set()
    )
    assert set(contents(vault.root)) - {LISTED} == places | pictures
    there = vault.database.execute(
        "SELECT file_path, file_sha256, sound_sha256, sound_bytes, file_size_bytes FROM cx_recording"
    ).fetchall()
    assert {path for path, *_ in there} == places
    assert all(
        hashlib.sha256((vault.root / path).read_bytes()).hexdigest() == sha256
        for path, sha256, *_ in there
    )
    assert all(0 < heard <= size for *_, heard, size in there)
    origins = vault.database.execute(
        "SELECT file_path, converted_from FROM cx_recording WHERE source_sound_sha256 IS NOT NULL"
    ).fetchall()
    assert dict(origins) == {
        one.place: CONVERTED[one.kind] for one in family if comes(one) and one.kind in CONVERTED
    }
    assert not (vault.folder / "incoming").exists()


def test_the_family_ends_in_its_folders(tmp_path: Path, family: Family) -> None:
    before = contents(family.music)
    with Vault.create(tmp_path / "v") as vault:
        result = importer.take_in(vault, family.music, workers=3)
        expect(vault, family.music, made.MUSIC, result)
        assert contents(family.music) == before  # and nothing in the source is another
        assert sorted(
            one.source.relative_to(family.music.resolve()).as_posix() for one in result.of("failed")
        ) == sorted(made.FAILS)
        added, how, source, finished = vault.database.execute(
            "SELECT recordings_added, how, source, finished_at FROM cx_import"
        ).fetchone()
        assert (added, how, source) == (
            len(result.of("transferred")),
            "copy",
            str(family.music.resolve()),
        ) and finished
        for one in made.MUSIC:
            if comes(one) and "cx_title" in one.gives:
                said = vault.database.execute(
                    "SELECT cx_title FROM cx_recording WHERE file_path = ?", (one.place,)
                ).fetchone()
                assert said == (one.gives["cx_title"],)
        names = {name for (name,) in vault.database.execute("SELECT name FROM cx_name")}
        assert "The Paper Lanterns" in names and "Paper Lanterns" not in names

        said = telling.imported(result, vault.purpose)
        assert "came in." in said and "copy-protected" in said and "there already" in said
        assert not [
            word
            for word in ("cover.jpg", "notes.txt", "DS_Store", ".m3u", "not audio")
            if word in said
        ]
        assert result.others and result.log is not None
        with result.log.open(encoding="utf-8", newline="") as file:
            lines = list(csv.DictReader(file))
        assert len(lines) == len(result.outcomes) + 2  # the cover, and the others
        assert lines[-1]["reason"] == f"{result.others} files there are no audio"

        held, before_rows = contents(vault.root), rows(vault)
        again = importer.take_in(vault, family.music, workers=3)
        assert not again.of("transferred") and again.import_id is None
        assert contents(vault.root) == held and rows(vault) == before_rows


def test_the_radio_family_ends_in_its_folders(tmp_path: Path, family: Family) -> None:
    with Vault.create(tmp_path / "v", "spoken") as vault:
        result = importer.take_in(vault, family.radio, workers=2)
        expect(vault, family.radio, made.RADIO, result)
        shows = vault.database.execute(
            "SELECT name, count(*) FROM cx_recording JOIN cx_name ON name_id = show_id GROUP BY 1"
        ).fetchall()
        assert dict(shows) == {"The Harbour Watch": 7, "Captain Nettle's Kitchen": 1}
        said = telling.imported(result, vault.purpose)
        assert (
            "episodes came in." in said
            and "1 of them has no date" in said
            and "1 of them says not whose it is" in said
        )


def test_a_dry_run_says_the_same_and_writes_nothing(tmp_path: Path, family: Family) -> None:
    told = importer.dry_run(tmp_path / "v", family.music, workers=2)
    assert not (tmp_path / "v").exists() and told.log is None
    assert {one.destination for one in told.of("transferred")} == {
        one.place for one in made.MUSIC if comes(one)
    }
    assert "would come in" in telling.imported(told, importer.purposes.known("music"))


def test_a_move_removes_what_is_safe_and_nothing_else(tmp_path: Path, own_family: Family) -> None:
    source = own_family.music
    twin = source / "Loose" / "twin.mp3"
    first = next(
        one for one in made.MUSIC if comes(one) and one.kind == "mp3" and "cx_album" in one.gives
    )
    shutil.copy2(source / first.path, twin)
    left = {one.path for one in made.MUSIC if not comes(one) or one.kind in CONVERTED} | set(
        made.OTHERS
    )
    others = {path for path in contents(source) if path.endswith(".m3u8")}
    with Vault.create(tmp_path / "v") as vault:
        result = importer.take_in(vault, source, move=True, workers=2)
        assert {one.action for one in result.of("transferred")} == {"move", "convert"}
        assert "Their originals stay" in telling.imported(result, vault.purpose)
        assert set(contents(vault.root)) == {one.place for one in made.MUSIC if comes(one)} | {
            BESIDE,
            LISTED,
        }
        # the twin had the very same bytes; `Again/copy.mp3` only the same sound
        assert set(contents(source)) == left | others and not twin.exists()
        reasons = {one.source.name: one.reason for one in result.of("skipped")}
        assert (
            "the original was removed" in reasons["twin.mp3"]
            and "so it was left" in reasons["copy.mp3"]
        )


def test_an_original_that_changed_meanwhile_stays(
    tmp_path: Path, own_family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "one"
    source.mkdir()
    file = shutil.copy2(own_family.music / made.MUSIC[0].path, source / "a.mp3")
    settle = importer._Import._settle

    def touched(self: Any, item: Any, one: Any) -> Any:
        os.utime(file, (1, 1))
        return settle(self, item, one)

    monkeypatch.setattr(importer._Import, "_settle", touched)
    with Vault.create(tmp_path / "v") as vault:
        [one] = importer.take_in(vault, source, move=True).outcomes
        assert one.outcome == "transferred" and "it was left" in one.reason and file.exists()


STOP = """
import os, sys
from qaudio import importer, naming, parallel
from qaudio.vault import Vault
at, count, vault, source, move = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5] == "move"
where, name = {"placed": (naming, "place"), "written": (importer._Import, "_write"), "recorded": (importer._Import, "_remove_original"),
               "said": (importer._Import, "_tell"), "ended": (importer._Import, "_end")}[at]
real, calls = getattr(where, name), 0
def stop(*given, **more):
    global calls
    calls += 1
    done = None if at == "ended" else real(*given, **more)
    if calls == count:
        os._exit(9)
    return done
setattr(where, name, stop)
with Vault.open(vault) as opened:
    importer.take_in(opened, source, move=move, workers=2)
"""


@pytest.mark.parametrize(
    ("at", "count", "how"),
    [("placed", 3, "copy"), ("placed", 12, "move"), ("written", 1, "move"), ("written", 14, "copy"), ("recorded", 2, "move"),
     ("recorded", 11, "move"), ("said", 6, "move"), ("ended", 1, "copy")],
)  # fmt: skip
def test_killed_and_run_again_it_ends_the_same(
    tmp_path: Path, own_family: Family, at: str, count: int, how: str
) -> None:
    source = own_family.music
    with Vault.create(tmp_path / "whole") as vault:
        importer.take_in(vault, source, workers=2)
        expected, files = rows(vault), contents(vault.root)
    Vault.create(tmp_path / "v").close()
    ended = subprocess.run(
        [sys.executable, "-c", STOP, at, str(count), str(tmp_path / "v"), str(source), how],
        capture_output=True,
    )
    assert ended.returncode == 9, ended.stderr.decode()
    before = set(contents(tmp_path / "v"))
    with Vault.open(tmp_path / "v") as vault:
        # whatever is not at its source any more is in the vault, and in the database
        gone = {one.place for one in made.MUSIC if comes(one) and not (source / one.path).exists()}
        assert gone <= before and gone <= {
            path for (path,) in vault.database.execute("SELECT file_path FROM cx_recording")
        }
        importer.take_in(vault, source, move=how == "move", workers=2)
        assert contents(vault.root) == files and rows(vault) == expected
        assert not (vault.folder / "incoming").exists()
        assert not importer.take_in(vault, source, workers=2).of("transferred")


def test_stopped_by_hand_it_goes_on(
    tmp_path: Path, family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(importer, "BATCH", 1)
    with Vault.create(tmp_path / "whole") as vault:
        importer.take_in(vault, family.music, workers=2)
        expected = rows(vault)
    with Vault.create(tmp_path / "v") as vault:
        done = 0

        def tell(what: str, total: int, now: int, name: str) -> None:
            nonlocal done
            done = now if what == "copying" else 0

        first = importer.take_in(
            vault, family.music, workers=1, progress=tell, cancelled=lambda: done > 0
        )
        assert (
            first.stopped
            and first.of("transferred")
            and "goes on from there" in telling.imported(first, vault.purpose)
        )
        assert os.listdir(vault.folder / "incoming") == [importer.JUDGED]
        importer.take_in(vault, family.music, workers=2)
        assert rows(vault) == expected and not (vault.folder / "incoming").exists()
        # stopped while it only reads, nothing is written at all
        held = rows(vault)
        assert (
            importer.take_in(vault, family.radio, cancelled=lambda: True).stopped
            and rows(vault) == held
        )


def test_a_folder_used_where_it_lies_is_not_touched(tmp_path: Path, own_family: Family) -> None:
    root = own_family.music
    before = contents(root)
    with Vault.create(root, in_place=True) as vault:
        report = scan.scan(vault, workers=2)
        after = contents(root)
        assert after.pop(LISTED) and after == before
        there = {one.path for one in made.MUSIC if one.left != "protected"}
        assert set(report.added) == there and [path for path, _why in report.left] == [
            one.path for one in made.MUSIC if one.left == "protected"
        ]
        assert sorted(path for path, _why in report.failed) == sorted(made.FAILS)
        assert vault.database.execute("SELECT how, recordings_added FROM cx_import").fetchall() == [
            ("in place", len(there))
        ]
        # albums are judged by the folders they lie in
        [(songs,)] = vault.database.execute(
            "SELECT count(*) FROM cx_recording JOIN cx_release USING (release_id) WHERE cx_album = 'Night Ferry'"
        )
        assert songs == sum(
            one.gives.get("cx_album") == "Night Ferry"
            for one in made.MUSIC
            if one.left != "protected"
        )
        held = rows(vault)
        again = scan.scan(vault, workers=2)
        assert (
            not again
            and rows(vault) == held
            and "Nothing has changed" in telling.scanned(again, vault.purpose)
        )
        with pytest.raises(QaudioError, match="where it lies"):
            importer.take_in(vault, own_family.radio)


def test_a_recording_that_was_missing_comes_back(tmp_path: Path, own_family: Family) -> None:
    source = tmp_path / "one"
    source.mkdir()
    shutil.copy2(own_family.music / made.MUSIC[0].path, source / "a.mp3")
    with Vault.create(tmp_path / "v") as vault:
        [one] = importer.take_in(vault, source).outcomes
        (vault.root / one.destination).unlink()
        shutil.copy2(own_family.music / made.MUSIC[1].path, vault.root / "b.mp3")
        assert scan.scan(vault).missing == [one.destination]
        [again] = importer.take_in(vault, source).outcomes
        assert again.destination == one.destination
        assert vault.database.execute(
            "SELECT recording_id, missing_since FROM cx_recording WHERE file_path = ?",
            (one.destination,),
        ).fetchall() == [(1, None)]


def test_what_cannot_be(tmp_path: Path, family: Family, monkeypatch: pytest.MonkeyPatch) -> None:
    with Vault.create(tmp_path / "v") as vault:
        (vault.root / "sub").mkdir()
        with pytest.raises(QaudioError, match="is in the vault itself"):
            importer.take_in(vault, vault.root / "sub")
        with pytest.raises(QaudioError, match="There is no"):
            importer.take_in(vault, tmp_path / "nothing")
        monkeypatch.setattr(
            importer.shutil, "disk_usage", lambda path: type("Room", (), {"free": 1000})()
        )
        with pytest.raises(QaudioError, match="not enough room"):
            importer.take_in(vault, family.music)
        assert contents(vault.root) == {} and rows(vault)[0] == []


def test_fingerprints_in_one_reading(tmp_path: Path) -> None:
    data = os.urandom(3 * importer.CHUNK + 17)
    file = tmp_path / "x"
    file.write_bytes(data)
    edge = importer.CHUNK
    for parts in (
        [(0, len(data))],
        [(5, 10), (edge - 3, 7), (edge + 4, 2 * edge)],
        [(edge, 9), (0, 9)],
        [],
    ):
        heard = hashlib.sha256(
            b"".join(data[start : start + size] for start, size in parts)
        ).hexdigest()
        assert reading.prints(file, parts) == (hashlib.sha256(data).hexdigest(), heard)


def test_the_picture_of_a_show_comes_with_its_episodes(tmp_path: Path, family: Family) -> None:
    radio = tmp_path / "radio"
    shutil.copytree(family.radio, radio)
    (radio / "Harbour Watch/folder.jpg").write_bytes(made.MOSS)
    (radio / "cover.jpg").write_bytes(made.SAND)  # beside several shows: it is nobody's
    with Vault.create(tmp_path / "v", "spoken") as vault:
        importer.take_in(vault, radio, workers=2)
        pictures = [one.relative_to(vault.root).as_posix() for one in vault.root.glob("*/*.jpg")]
        assert pictures == ["The Harbour Watch/show.jpg"]
        [(name, mark)] = vault.database.execute("SELECT name, picture FROM cx_portrait JOIN cx_name USING (name_id)").fetchall()  # fmt: skip
        assert name == "The Harbour Watch" and mark


def test_the_picture_of_an_artist_comes_with_their_albums(tmp_path: Path, family: Family) -> None:
    music = tmp_path / "from/The Paper Lanterns"
    shutil.copytree(family.music / "Night Ferry", music / "Night Ferry")
    (music / "Artist.jpg").write_bytes(made.MOSS)
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, tmp_path / "from", workers=2)
        assert (vault.root / "The Paper Lanterns/artist.jpg").read_bytes() == made.MOSS
