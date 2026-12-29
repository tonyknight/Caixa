"""Taking videos in: the family's folders and names, copies and moves, twins, room, and stopping."""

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

import pytest
import video_family as made
from video_family import Family

from qvideo import importer, purposes, telling
from qvideo.errors import QvideoError
from qvideo.vault import Vault

BESIDE = {
    "music": {f"The Paper Lanterns/[The Paper Lanterns] [Night Ferry] [1981]{end}" for end in (".jpg", ".en.srt")},
    "home": {"2011/boat.xmp"},
}  # fmt: skip
PURPOSE = {"music": "entertainment", "home": "home"}
WHAT = {"music": made.MUSIC, "home": made.HOME}


def contents(folder: Path) -> dict[str, str]:
    """Every file below a folder with its fingerprint and its date, but qvideo's own."""
    return {
        path.relative_to(
            folder
        ).as_posix(): f"{hashlib.sha256(path.read_bytes()).hexdigest()} {path.stat().st_mtime_ns}"
        for path in sorted(folder.rglob("*"))
        if path.is_file() and path.relative_to(folder).parts[0] not in (".qvideo", "index.html")
    }


def rows(vault: Vault) -> list[Any]:
    """Everything the database says that does not depend on when it was written."""
    ask = vault.database.execute
    columns = [name for (name,) in ask("SELECT name FROM pragma_table_info('cx_video')")
               if name not in ("video_id", "import_id", "added_at", "last_seen_at")]  # fmt: skip
    return [
        ask(f"SELECT {', '.join(columns)} FROM cx_video ORDER BY file_path").fetchall(),
        ask("SELECT file_path, role, position, spelling, name FROM cx_credit JOIN cx_name USING (name_id) JOIN cx_video USING (video_id) ORDER BY 1, 2, 3").fetchall(),
        ask("SELECT name, sort_name FROM cx_name ORDER BY name_key").fetchall(),
        ask("SELECT spelling, uses FROM cx_spelling ORDER BY 1").fetchall(),
        ask("SELECT tag, kind, said_by FROM cx_tag ORDER BY tag_key").fetchall(),
        ask("SELECT file_path, position, tag, spelling, said_as, category FROM cx_video_tag JOIN cx_tag USING (tag_id) JOIN cx_video USING (video_id) ORDER BY 1, 2").fetchall(),
        ask("SELECT file_path, field, source_tag FROM cx_value_source JOIN cx_video USING (video_id) ORDER BY 1, 2").fetchall(),
        ask("SELECT genre FROM cx_genre ORDER BY 1").fetchall(),
    ]  # fmt: skip


def went(result: importer.Result, source: Path) -> dict[str, importer.Outcome]:
    return {one.source.relative_to(source.resolve()).as_posix(): one for one in result.outcomes}


@pytest.mark.parametrize("which", ["music", "home"])
def test_the_family_ends_in_its_folders(tmp_path: Path, family: Family, which: str) -> None:
    source, files = getattr(family, which), WHAT[which]
    before = contents(source)
    with Vault.create(tmp_path / "v", PURPOSE[which]) as vault:
        told: list[importer.Result] = []
        result = importer.take_in(
            vault, source, workers=3, before=lambda one: told.append(vars(one).copy())
        )
        assert contents(source) == before  # nothing in the source is another
        ended = went(result, source)
        for one in files:
            end = ended[one.path]
            if one.place:
                assert (end.outcome, end.destination) == ("transferred", one.place), end
            elif one.left == "cannot be read":
                assert end.outcome == "failed" and one.left in end.reason
            else:
                assert end.outcome == "skipped" and end.reason.startswith(one.left or "?"), end
        there = contents(vault.root)
        assert set(there) == {one.place for one in files if one.place} | BESIDE[which]
        # the bytes and the times of their originals
        assert all(there[one.place] == before[one.path] for one in files if one.place)
        assert not (vault.folder / "incoming").exists()
        assert told[0]["videos"] == len(result.of("transferred")) and told[0]["bytes"] == sum(
            (vault.root / one).stat().st_size for one in there
        )

        ask = vault.database.execute
        for one in files:
            if not one.place:
                continue
            title, date, time, offset, note, caption = ask(
                "SELECT cx_title, cx_date, cx_time, cx_utc_offset, cx_note, cx_caption FROM cx_video WHERE file_path = ?", (one.place,)
            ).fetchone()  # fmt: skip
            assert (title, date, time, offset, note, caption) == tuple(
                one.gives.get(name)
                for name in ("title", "date", "time", "offset", "note", "caption")
            ), one.path
        added, how, came_from, finished = ask(
            "SELECT videos_added, how, source, finished_at FROM cx_import"
        ).fetchone()
        assert (added, how, came_from) == (
            len(result.of("transferred")),
            "copy",
            str(source.resolve()),
        )
        assert finished
        assert ask("SELECT count(*) FROM cx_video WHERE came_as LIKE ? || '/%'", (source.name,)).fetchone() == (added,)  # fmt: skip

        assert result.log is not None
        with result.log.open(encoding="utf-8", newline="") as file:
            lines = list(csv.DictReader(file))
        assert len(lines) == len(result.outcomes) + bool(result.others)

        held, before_rows = contents(vault.root), rows(vault)
        again = importer.take_in(vault, source, workers=3)
        assert not again.of("transferred") and again.import_id is None
        assert contents(vault.root) == held and rows(vault) == before_rows


def test_what_the_summary_says(tmp_path: Path, family: Family) -> None:
    with Vault.create(tmp_path / "m", "entertainment") as vault:
        said = telling.imported(importer.take_in(vault, family.music), vault.purpose)
    assert said.splitlines()[0] == "14 videos came in."
    for one in ("  1 of them says not whose it is, and is in Unsorted.", "  2 of them are of kinds that browsers do not play. They are on the page, and open in another program.",
                "1 video was there already.", "1 video is copy-protected: no browser can play it, so it was left where it is.", "1 file could not be read:"):  # fmt: skip
        assert one in said.splitlines(), said
    assert "notes.txt" not in said and "no video" not in said
    with Vault.create(tmp_path / "h") as vault:
        said = telling.imported(importer.take_in(vault, family.home), vault.purpose)
        kinds = dict(vault.database.execute("SELECT tag, kind FROM cx_tag"))
    for one in ("  3 of them have no date, and are in Undated.", "  1 of them has a number behind the name now, as another there is called the same:",
                "  Undated/clip 2.mp4", "1 clip of a Live Photo stayed with its photo."):  # fmt: skip
        assert one in said.splitlines(), said
    # a field for people in one file says it for all of them; the rest is asked about
    assert kinds["Ana Cruz"] == kinds["Rui Prado"] == "person" and kinds["sailing"] == "subject"
    assert kinds["Lake House"] is None


def test_a_dry_run_says_the_same_and_writes_nothing(tmp_path: Path, family: Family) -> None:
    told = importer.dry_run(tmp_path / "v", family.home, workers=2)
    assert not (tmp_path / "v").exists() and told.log is None
    assert {one.destination for one in told.of("transferred")} == {
        one.place for one in made.HOME if one.place
    }
    said = telling.imported(told, purposes.known("home"))
    assert "would come in" in said and "free." in said and "Nothing was written." in said
    # and of each what a preview tells: its year, which is its folder, and who and what is in it
    for one in told.of("transferred"):
        assert (one.year or "Undated") == str(one.destination).split("/")[0] and not one.by
    with_names = {str(one.destination): one.tagged for one in told.of("transferred") if "[" in str(one.destination)}  # fmt: skip
    assert with_names and all(names for names in with_names.values())
    songs = importer.dry_run(tmp_path / "w", family.music, purpose="entertainment", workers=2)
    assert {one.by or "Unsorted" for one in songs.of("transferred")} == {
        one.place.split("/")[0] for one in made.MUSIC if one.place
    }
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, family.home)
    held = {p: p.stat().st_mtime_ns for p in (tmp_path / "v").rglob("*")}
    told = importer.dry_run(tmp_path / "v", family.home, workers=2)
    assert not told.of("transferred")
    assert held == {p: p.stat().st_mtime_ns for p in (tmp_path / "v").rglob("*")}


def test_a_move_removes_what_is_safe_and_nothing_else(tmp_path: Path, own_family: Family) -> None:
    source = own_family.home
    twin = source / "other" / "(2010) [Rui Prado].mp4"
    shutil.copy2(source / "clip.mp4", twin)
    stays = {one.path for one in made.HOME if not one.place} | set(made.WITH_HOME) - {"boat.xmp"}
    files = {one.place: (source / one.path).stat().st_ino for one in made.HOME if one.place}
    stays -= {"other/clip again.mp4"}
    with Vault.create(tmp_path / "v") as vault:
        result = importer.take_in(vault, source, move=True, workers=2)
        assert {one.action for one in result.of("transferred")} == {"move"}
        # of three with the same film the one whose name says most came in, and the others went
        places = {one.place for one in made.HOME if one.place} - {"Undated/clip.mp4", "Undated/clip 2.mp4"}  # fmt: skip
        assert set(contents(vault.root)) == places | BESIDE["home"] | {"2010/(2010) [Rui Prado].mp4", "Undated/clip.mp4"}  # fmt: skip
        assert set(contents(source)) == stays
        assert all(
            "the original was removed" in one.reason
            for one in result.reasons[importer.THERE]
        )  # fmt: skip
        # on the same disk they are the very files, not copies
        assert all((vault.root / place).stat().st_ino == files[place] for place in places)
        assert "takes almost no room" in telling.coming(result, vault.purpose)


def test_a_twin_whose_name_says_more_is_kept(tmp_path: Path, own_family: Family) -> None:
    source = tmp_path / "one"
    source.mkdir()
    shutil.copy2(own_family.home / "clip.mp4", source / "clip.mp4")
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, source)
        shutil.copy2(source / "clip.mp4", source / "(2010) [Rui Prado].mp4")
        result = importer.take_in(vault, source, move=True)
        said = telling.imported(result, vault.purpose)
        assert "has a tag that the other lacks" in said and "Rui Prado: " in said
        assert os.listdir(source) == ["(2010) [Rui Prado].mp4"]


def test_the_same_film_in_another_file_is_the_same_video(tmp_path: Path, own_family: Family) -> None:  # fmt: skip
    source = tmp_path / "one"
    source.mkdir()
    shutil.copy2(own_family.music / made.MUSIC[0].path, source / "[Rui Prado] [Fog].mp4")
    with Vault.create(tmp_path / "v", "entertainment") as vault:
        importer.take_in(vault, source)
        made.tags(ItemList_Title="Another")(source / "[Rui Prado] [Fog].mp4")
        [one] = importer.take_in(vault, source, move=True).outcomes
        assert one.reason == "there already: Rui Prado/[Rui Prado] [Fog].mp4; it is not the very same file, so it was left"  # fmt: skip
        assert one.source.exists()


def test_an_artist_keeps_their_folder(tmp_path: Path, own_family: Family) -> None:
    with Vault.create(tmp_path / "v", "entertainment") as vault:
        (vault.root / "paper lanterns").mkdir()
        importer.take_in(vault, own_family.music)
        folders = {path.name for path in vault.root.iterdir() if path.is_dir()} - {".qvideo"}
        assert folders == {"paper lanterns", "Rui Prado", "The Paper Lanterns & Rui Prado", "Marta Quill", "Kettle & Flint", "Unsorted"}  # fmt: skip
        names = {name for (name,) in vault.database.execute("SELECT name FROM cx_name")}
        assert "The Paper Lanterns" in names and "PAPER LANTERNS" not in names


def test_an_original_that_changed_meanwhile_stays(
    tmp_path: Path, own_family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "one"
    source.mkdir()
    file = shutil.copy2(own_family.home / "clip.mp4", source / "a.mp4")
    settle = importer._Import._settle

    def touched(self: Any, item: Any, one: Any) -> Any:
        os.utime(file, (1, 1))
        return settle(self, item, one)

    monkeypatch.setattr(importer._Import, "_settle", touched)
    with Vault.create(tmp_path / "v") as vault:
        [one] = importer.take_in(vault, source, move=True).outcomes
        assert one.outcome == "transferred" and "it was left" in one.reason and file.exists()


def test_what_lies_there_already_stays(tmp_path: Path, own_family: Family) -> None:
    """Neither a file of the same name is replaced, nor one beside it."""
    source = tmp_path / "one"
    source.mkdir()
    shutil.copy2(own_family.home / "clip.mp4", source / "clip.mp4")
    (source / "clip.srt").write_bytes(b"new")
    with Vault.create(tmp_path / "v") as vault:
        (vault.root / "Undated").mkdir()
        (vault.root / "Undated/clip.srt").write_bytes(b"old")
        [one] = importer.take_in(vault, source).outcomes
        assert one.destination == "Undated/clip 2.mp4" and one.renamed
        assert (vault.root / "Undated/clip.srt").read_bytes() == b"old"
        assert (vault.root / "Undated/clip 2.srt").read_bytes() == b"new"
        [(beside,)] = vault.database.execute("SELECT beside FROM cx_video").fetchall()
        assert json.loads(beside) == ["Undated/clip 2.srt"]


STOP = """
import os, sys
from qvideo import importer, naming
from qvideo.vault import Vault
at, count, vault, source, move = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5] == "move"
where, name = {"placed": (naming, "place"), "beside": (naming, "put"), "written": (importer._Import, "_write"),
               "recorded": (importer._Import, "_remove_original"), "said": (importer._Import, "_tell"), "ended": (importer._Import, "_end")}[at]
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
    [("placed", 3, "copy"), ("placed", 11, "move"), ("beside", 14, "copy"), ("beside", 15, "move"), ("written", 1, "move"), ("written", 13, "copy"),
     ("recorded", 2, "move"), ("recorded", 14, "move"), ("said", 6, "move"), ("ended", 1, "copy")],
)  # fmt: skip
def test_killed_and_run_again_it_ends_the_same(
    tmp_path: Path, own_family: Family, at: str, count: int, how: str
) -> None:
    source = own_family.home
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
        gone = {one.place for one in made.HOME if one.place and not (source / one.path).exists()}
        assert gone <= before and gone <= {
            path for (path,) in vault.database.execute("SELECT file_path FROM cx_video")
        }
        importer.take_in(vault, source, move=how == "move", workers=2)
        assert contents(vault.root) == files and rows(vault) == expected
        assert not (vault.folder / "incoming").exists()
        assert not importer.take_in(vault, source, workers=2).of("transferred")
        if how == "move":
            assert not [one.path for one in made.HOME if one.place and (source / one.path).exists()]


def test_stopped_by_hand_it_goes_on(
    tmp_path: Path, family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(importer.reading, "READ", 1)
    with Vault.create(tmp_path / "whole") as vault:
        importer.take_in(vault, family.home, workers=2)
        expected = rows(vault)
    with Vault.create(tmp_path / "v") as vault:
        done = 0

        def tell(what: str, total: int, now: int, name: str) -> None:
            nonlocal done
            done = now if what == "copying" else 0

        first = importer.take_in(
            vault, family.home, workers=1, progress=tell, cancelled=lambda: done > 0
        )
        assert first.stopped and first.of("transferred")
        assert "goes on from there" in telling.imported(first, vault.purpose)
        importer.take_in(vault, family.home, workers=2)
        assert rows(vault) == expected and not (vault.folder / "incoming").exists()
        # stopped while it only reads, nothing is written at all
        assert importer.take_in(vault, family.music, cancelled=lambda: True).stopped
        assert rows(vault) == expected


def test_what_was_copied_before_is_not_opened_again(tmp_path: Path, own_family: Family) -> None:
    home = own_family.home
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, home)
        read: list[int] = []
        again = importer.take_in(
            vault,
            home,
            progress=lambda what, total, done, name: read.append(total if what == "reading" else 0),
        )
        assert max(read) < 8 and len(again.reasons[importer.THERE]) == len(made.HOME) - 1
        # one that is another now is looked at, and what it was stays
        made.film(home / "clip.mp4", "avc", 77)
        [new] = importer.take_in(vault, home).of("transferred")
        assert new.destination == "Undated/clip 3.mp4"


def test_what_cannot_be(tmp_path: Path, family: Family, monkeypatch: pytest.MonkeyPatch) -> None:
    with Vault.create(tmp_path / "v") as vault:
        (vault.root / "sub").mkdir()
        with pytest.raises(QvideoError, match="is in the vault itself"):
            importer.take_in(vault, vault.root / "sub")
        with pytest.raises(QvideoError, match="There is no"):
            importer.take_in(vault, tmp_path / "nothing")
        monkeypatch.setattr(
            importer.shutil, "disk_usage", lambda path: type("Room", (), {"free": 1000})()
        )
        with pytest.raises(QvideoError, match="not enough room for this: it needs .* has 1 KB free"):  # fmt: skip
            importer.take_in(vault, family.home)
        assert contents(vault.root) == {} and rows(vault)[0] == []
    with Vault.create(tmp_path / "there", in_place=True) as vault:
        with pytest.raises(QvideoError, match="where it lies"):
            importer.take_in(vault, family.home)


def test_a_disk_without_links(tmp_path: Path, own_family: Family, monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip

    def refuses(*given: Any, **more: Any) -> None:
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(os, "link", refuses)
    with Vault.create(tmp_path / "v") as vault:
        result = importer.take_in(vault, own_family.home, move=True, workers=2)
        assert set(contents(vault.root)) == {one.place for one in made.HOME if one.place} | BESIDE["home"]  # fmt: skip
        assert result.needed > 0 and not (own_family.home / "clip.mp4").exists()
