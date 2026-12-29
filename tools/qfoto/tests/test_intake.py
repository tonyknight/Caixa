"""Taking photos in: the family's folders and names, duplicates, moves, and being stopped."""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

import pytest
from photo_family import SIZE, Family

from PIL import Image

from qfoto import exiftool, intake, parallel, thumbnails, video
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool
from qfoto.library import Library

ZONE = "America/New_York"


def contents(folder: Path) -> dict[str, bytes]:
    """Every file below a folder, but qfoto's own."""
    return {
        str(p.relative_to(folder)): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.relative_to(folder).parts[0] not in (".qfoto", "index.html")
    }


def expected(family: Family, entry: dict[str, Any]) -> re.Pattern[str]:
    """What the list says a photo becomes, with its three digits, and a number if it may have one."""
    digits = int(hashlib.sha256(family[entry["file"]].read_bytes()).hexdigest()[:8], 16) % 1000
    path = re.escape(entry["becomes"]).replace(re.escape("###"), f"{digits:03}")
    if entry["becomes"].startswith("Undated/"):
        path = re.sub(r"(\\\.\w+)$", r"(?: \\d)?\1", path)
    return re.compile(path)


@pytest.fixture
def library(tmp_path: Path) -> Any:
    with Library.create(tmp_path / "library", time_zone=ZONE) as opened:
        yield opened


@pytest.fixture
def few(tmp_path: Path, family: Family) -> Path:
    """Seven files: two names alike, a photo and its copy, one with a sidecar, a video, a letter."""
    folder = tmp_path / "few"
    for name in ("Camera/IMG_0001.JPG", "Copies/IMG_0001 copy.JPG", "Same name/1/x.jpg", "Same name/2/x.jpg", "Sidecars/DSC_0101.JPG", "Sidecars/DSC_0101.JPG.xmp", "Broken/a letter.jpg"):  # fmt: skip
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(family[name], folder / name)
    return folder


def test_the_family_ends_in_the_folders_and_names_of_its_list(
    library: Library, family: Family
) -> None:
    before = contents(family.folder)
    result = intake.take_in(library, family.folder, workers=3)
    went = {str(one.source.relative_to(family.folder)): one for one in result.outcomes}
    for entry in family.photos:
        name = entry["file"]
        if name in family.without or entry.get("why") == "hidden":
            continue
        one = went[name]
        if entry.get("needs") == "rawpy" and importlib.util.find_spec("rawpy") is None:
            assert one.outcome == "skipped" and "pip install rawpy" in one.reason
        elif entry["becomes"]:
            assert one.outcome == "transferred", (name, one)
            assert expected(family, entry).fullmatch(one.destination), (name, one.destination)
        elif entry["why"] == "duplicate":
            assert one.outcome == "skipped" and one.reason.startswith("duplicate of 2023/7 - July/")
        else:
            assert one.outcome == "skipped" and one.reason
    assert not result.failed_or_stopped
    assert contents(family.folder) == before  # the source is byte for byte what it was
    places = [one.destination for one in result.of("transferred")]
    assert len(places) == len({p.casefold() for p in places})
    rows = library.database.execute("SELECT file_path, file_sha256 FROM cx_photo").fetchall()
    assert sorted(path for path, _ in rows) == sorted(places)
    assert all(intake.hash_of(library.root / path) == sha256 for path, sha256 in rows)
    assert not (library.folder / "incoming").exists()
    added, how, finished = library.database.execute(
        "SELECT photos_added, how, finished_at FROM cx_import"
    ).fetchone()
    assert (added, how) == (len(places), "import") and finished


def test_the_log_has_a_line_for_every_file(library: Library, family: Family) -> None:
    result = intake.take_in(library, family.folder)
    assert result.log is not None and result.log.parent == library.logs
    with result.log.open(encoding="utf-8", newline="") as file:
        lines = list(csv.DictReader(file))
    assert (
        list(lines[0])
        == "timestamp source action destination renamed outcome reason sha256".split()
    )
    assert len(lines) == len(result.outcomes)
    assert {line["outcome"] for line in lines} == {"transferred", "skipped"}
    for line in lines:
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d", line["timestamp"])
        assert line["reason"] or line["outcome"] == "transferred"
    renamed = [line["destination"] for line in lines if line["renamed"]]
    assert [p for p in renamed if p.startswith("Undated/x")] == [
        f"Undated/x {n}.jpg" for n in (2, 3, 4, 5)
    ]


def test_importing_again_adds_nothing_even_after_an_edit(library: Library, few: Path) -> None:
    first = intake.take_in(library, few)
    held = contents(library.root)
    again = intake.take_in(library, few)
    assert not again.of("transferred") and contents(library.root) == held
    assert again.import_id is None
    assert library.database.execute("SELECT count(*) FROM cx_import").fetchone() == (1,)
    edited = library.root / first.of("transferred")[0].destination
    with Exiftool() as tool:
        tool.write(["-overwrite_original", "-XMP-dc:Subject=changed", str(edited)])
    held = contents(library.root)
    assert not intake.take_in(library, few).of("transferred") and contents(library.root) == held


def test_duplicates_are_kept_when_the_library_says_so(tmp_path: Path, few: Path) -> None:
    with Library.create(tmp_path / "library", time_zone=ZONE, duplicates="keep") as library:
        result = intake.take_in(library, few)
        assert len(result.of("transferred")) == 5
        assert (library.root / "2023/7 - July/(2023-07-04) 18-30-05 [042] 2.JPG").is_file()


def test_a_sidecar_comes_with_its_photo(library: Library, few: Path) -> None:
    result = intake.take_in(library, few)
    [place] = [o.destination for o in result.of("transferred") if o.source.name == "DSC_0101.JPG"]
    beside = library.root / f"{place}.xmp"
    assert beside.read_bytes() == (few / "Sidecars/DSC_0101.JPG.xmp").read_bytes()


def test_a_photo_that_cannot_be_read_never_stops_the_others(
    library: Library, few: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copy = shutil.copyfile

    def failing(source: Path, target: Path) -> Any:
        if source.name == "IMG_0001.JPG":
            raise OSError(5, "Input/output error", str(source))
        return copy(source, target)

    monkeypatch.setattr(shutil, "copyfile", failing)
    result = intake.take_in(library, few)
    assert [(o.source.name, o.reason) for o in result.of("failed")] == [
        ("IMG_0001.JPG", "Input/output error")
    ]
    assert len(result.of("transferred")) == 4  # its copy came in instead


def test_when_the_first_photo_fails_at_its_rows_the_others_come_in(
    library: Library, few: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real, calls = intake.rows.set_reading, []

    def failing(*given: Any) -> None:
        calls.append(1)
        if len(calls) == 1:
            raise OSError(5, "Input/output error")
        real(*given)

    monkeypatch.setattr(intake.rows, "set_reading", failing)
    result = intake.take_in(library, few, workers=1)
    assert len(result.of("failed")) == 1 and len(result.of("transferred")) >= 3
    [(added,)] = library.database.execute("SELECT photos_added FROM cx_import")
    assert added == len(result.of("transferred"))


def test_a_full_disk_stops_the_import_and_says_what_to_do(
    library: Library, few: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(source: Path, target: Path) -> Any:
        raise OSError(28, "No space left on device", str(target))

    monkeypatch.setattr(shutil, "copyfile", full)
    with pytest.raises(QfotoError, match="No space left.*safe.*run the same import again"):
        intake.take_in(library, few)
    assert contents(library.root) == {} and not (library.folder / "incoming").exists()


def test_a_missing_photo_that_comes_again_is_the_same_photo(library: Library, few: Path) -> None:
    first = intake.take_in(library, few).of("transferred")[0]
    database = library.database
    [photo_id] = database.execute(
        "SELECT photo_id FROM cx_photo WHERE file_path = ?", (first.destination,)
    ).fetchone()
    (library.root / first.destination).unlink()
    with database:
        database.execute(
            "UPDATE cx_photo SET missing_since = '2024' WHERE photo_id = ?", (photo_id,)
        )
    again = intake.take_in(library, few)
    [back] = again.of("transferred")
    assert again.import_id is None  # nothing was added
    assert database.execute(
        "SELECT file_path, missing_since FROM cx_photo WHERE photo_id = ?", (photo_id,)
    ).fetchone() == (back.destination, None)


def test_a_copied_edit_of_a_photo_is_known_by_what_it_is_now(library: Library, few: Path) -> None:
    """A photo brought from another qfoto library says its original; it is still recognized."""
    intake.take_in(library, few)
    with library.database:
        library.database.execute(
            "UPDATE cx_photo SET original_sha256 = ? WHERE photo_id = 1", ("a" * 64,)
        )
    assert not intake.take_in(library, few).of("transferred")


def test_cancelling_leaves_whole_photos_and_goes_on_later(
    library: Library, family: Family, unhurried: None
) -> None:
    calls = []
    stopped = intake.take_in(
        library, family.folder, workers=2, cancelled=lambda: bool(calls) or bool(calls.append(1))
    )
    assert stopped.stopped and 0 < len(stopped.of("transferred"))
    rest = intake.take_in(library, family.folder)
    assert not rest.stopped
    held = contents(library.root)
    assert len(held) == library.database.execute("SELECT count(*) FROM cx_photo").fetchone()[0] + 2


def test_exiftool_is_started_once_for_each_worker(
    library: Library, family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(parallel, "FEW", 1000)  # (or each is in a process of its own, with one)
    started = []
    start = subprocess.Popen

    def counted(words: list[str], **how: Any) -> Any:
        started.extend(words[:1] if "exiftool" in words[0] else [])
        return start(words, **how)

    monkeypatch.setattr(exiftool.subprocess, "Popen", counted)
    intake.take_in(library, family.folder, workers=3)
    assert 1 <= len(started) <= 3


def test_without_exiftool_nothing_is_done_and_it_is_said_once(
    library: Library, few: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(exiftool, "PLACES", ())
    with pytest.raises(QfotoError, match="needs exiftool"):
        intake.take_in(library, few)
    assert contents(library.root) == {}


# --- moving ---


def test_a_move_takes_only_what_the_library_holds(library: Library, few: Path) -> None:
    before = contents(few)
    result = intake.take_in(library, few, move=True)
    left = contents(few)
    assert set(left) == {"Broken/a letter.jpg"}  # (the copy was compared, and went too)
    held = set(contents(library.root).values())
    assert all(content in held for name, content in before.items() if name not in left)
    assert {one.action for one in result.of("transferred")} == {"move"}
    [duplicate] = [one for one in result.outcomes if "copy" in one.source.name]
    assert duplicate.reason.endswith("; the original was removed")
    assert (few / "Camera").is_dir()  # its folders stay


def test_a_duplicate_of_a_photo_edited_since_is_left(library: Library, few: Path) -> None:
    first = intake.take_in(library, few).of("transferred")[0]
    with Exiftool() as tool:
        edited = library.root / first.destination
        tool.write(["-overwrite_original", "-XMP-dc:Subject=changed", str(edited)])
    result = intake.take_in(library, few, move=True)
    assert set(contents(few)) == {
        "Camera/IMG_0001.JPG", "Copies/IMG_0001 copy.JPG", "Broken/a letter.jpg",
    }  # fmt: skip
    assert sum("changed since" in one.reason for one in result.outcomes) == 2


def test_an_original_that_changes_after_its_copy_is_left(
    library: Library, few: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settle = intake._Intake._settle

    def changing(self: Any, one: Any) -> Any:
        with one.photo.path.open("ab") as file:
            file.write(b"more")
        return settle(self, one)

    monkeypatch.setattr(intake._Intake, "_settle", changing)
    result = intake.take_in(library, few, move=True)
    assert len(contents(few)) == 6  # (only the copy of the first went: the library holds its bytes)
    assert all("changed after" in one.reason for one in result.of("transferred"))


def test_a_library_may_move_videos_and_copy_photos(tmp_path: Path, family: Family) -> None:
    source = tmp_path / "in"
    source.mkdir()
    shutil.copy2(family["Camera/IMG_0001.JPG"], source)
    if "Camera/IMG_0007.MOV" in family.without:
        pytest.skip("ffmpeg is not installed")
    shutil.copy2(family["Camera/IMG_0007.MOV"], source)
    settings = {"video": {"handling": "move", "naming": "original"}}
    with Library.create(tmp_path / "library", time_zone=ZONE, overrides=settings) as library:
        intake.take_in(library, source)
        assert set(contents(source)) == {"IMG_0001.JPG"}
        assert (library.root / "2021/12 - December/IMG_0007.MOV").is_file()


# --- being stopped ---

STEPS = {
    "copying": "intake.shutil.copyfile",
    "reading": "metadata.read",
    "placing": "intake.naming.place",
    "a sidecar": "intake._Intake._place_sidecar",
    "the rows": "intake.rows.add_photo",
    "what was read": "intake.rows.set_reading",
    "the thumbnails": "intake._Intake._place_thumbnails",
    "the faces": "faces.write_text",
    "the gallery": "index.write_text",
    "removing": "intake._Intake._remove_original",
    "a duplicate": "intake._Intake._remove_duplicate",
    "the log": "intake.Log.add",
}
PROGRAM = """
import functools, importlib, os, sys
from pathlib import Path
from qfoto import intake
from qfoto.library import Library
root, source, step, when, move = sys.argv[1:]
*way, name = step.split(".")
owner = functools.reduce(getattr, way[1:], importlib.import_module(f"qfoto.{way[0]}"))
real = getattr(owner, name)
calls = 0
def stopping(*given, **named):
    global calls
    calls += 1
    now = calls == (1 if way[0] in ("faces", "index") else 2)
    if now and when == "before": os._exit(9)
    done = real(*given, **named)
    if now and when == "after": os._exit(9)
    return done
setattr(owner, name, stopping)
with Library.open(root) as library:
    intake.take_in(library, source, move=move == "move", workers=1)
"""


@pytest.mark.parametrize("move", ["copy", "move"])
@pytest.mark.parametrize("when", ["before", "after"])
@pytest.mark.parametrize("step", list(STEPS))
def test_stopped_at_any_step_and_run_again(
    tmp_path: Path, family: Family, few: Path, step: str, when: str, move: str
) -> None:
    """Stopped as by a power cut, at the second photo that reaches a step."""
    if step in ("a sidecar", "a duplicate"):
        shutil.copytree(few / "Sidecars", few / "Sidecars too")  # so that there is a second
        shutil.copy2(family["Same name/3/x.jpg"], few / "Sidecars too/DSC_0101.JPG")
        shutil.copy2(few / "Same name/1/x.jpg", few / "another copy.jpg")
    if step == "the faces":
        shutil.copy2(family["Faces/face 1.jpg"], few)
    before = contents(few)
    whole, stopped = tmp_path / "whole", tmp_path / "stopped"
    for root in (whole, stopped):
        Library.create(root, time_zone=ZONE).close()
    other = tmp_path / "source too"
    shutil.copytree(few, other, copy_function=shutil.copy2)
    with Library.open(whole) as library:
        intake.take_in(library, other, move=move == "move", workers=1)
    ran = subprocess.run(
        [sys.executable, "-c", PROGRAM, str(stopped), str(few), STEPS[step], when, move]
    )
    never = move == "copy" and step in ("removing", "a duplicate")
    assert ran.returncode == (0 if never else 9)
    everywhere = set(contents(few).values()) | set(contents(stopped).values())
    everywhere |= {p.read_bytes() for p in (stopped / ".qfoto").glob("incoming/*")}
    assert set(before.values()) <= everywhere  # nothing is lost
    with Library.open(stopped) as library:
        result = intake.take_in(library, few, move=move == "move", workers=1)
        assert not result.of("failed")
        rows = (
            "SELECT file_path, file_sha256, original_sha256, cx_date_taken FROM cx_photo ORDER BY 1"
        )
        ended = library.database.execute(rows).fetchall()
    with Library.open(whole) as library:
        assert ended == library.database.execute(rows).fetchall()
    assert contents(stopped) == contents(whole)
    timeless = lambda folder: {  # noqa: E731  (when a photo was added is another moment)
        name: re.sub(rb'"added_at":"[^"]*"', b"", held) for name, held in contents(folder).items()
    }
    for made in ("thumbs", "faces", "gallery/data/full"):
        assert timeless(stopped / ".qfoto" / made) == timeless(whole / ".qfoto" / made)
    assert contents(few) == contents(other)


def test_an_interruption_leaves_the_library_whole(
    library: Library, few: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(*given: Any) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(intake.rows, "set_reading", interrupted)
    with pytest.raises(KeyboardInterrupt):
        intake.take_in(library, few)
    assert contents(library.root) == {} and not (library.folder / "incoming").exists()
    assert library.database.execute("SELECT count(*) FROM cx_photo").fetchone() == (0,)


# --- a dry run ---


def test_a_dry_run_says_what_would_happen_and_writes_nothing(
    tmp_path: Path, family: Family
) -> None:
    root = tmp_path / "library"
    told = intake.dry_run(root, family.folder, time_zone=ZONE)
    assert told.dry_run and not root.exists()
    with Library.create(root, time_zone=ZONE) as library:
        intake.take_in(library, family["Camera"])
    held = {p: p.stat().st_mtime_ns for p in sorted(root.rglob("*"))}
    more = intake.dry_run(root, family.folder)
    assert {p: p.stat().st_mtime_ns for p in sorted(root.rglob("*"))} == held
    with Library.open(root) as library:
        done = intake.take_in(library, family.folder)

    def ends(result: intake.Result) -> list[tuple[str, ...]]:
        return [
            (str(o.source), o.outcome, o.action, o.destination, o.reason) for o in result.outcomes
        ]

    assert ends(more) == ends(done)
    assert {o.destination for o in told.of("transferred")} == {
        path for path in contents(root) if not path.endswith(".xmp")
    }


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="needs links")
def test_a_link_to_a_photo_is_taken_in_as_the_photo(library: Library, few: Path) -> None:
    folder = few.parent / "links"
    folder.mkdir()
    (folder / "linked.jpg").symlink_to(few / "Same name/1/x.jpg")
    [one] = intake.take_in(library, folder).of("transferred")
    held = library.root / one.destination
    assert not held.is_symlink() and held.read_bytes() == (few / "Same name/1/x.jpg").read_bytes()


def test_a_photo_whose_metadata_cannot_be_read_comes_in_and_is_said(
    library: Library, family: Family, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = Exiftool.read

    def read(self: Exiftool, paths: Sequence[Path]) -> list[dict[str, Any]]:
        bad = [path.stat().st_size < 1000 for path in paths]
        return [{"Error": "File format error"} if b else r for b, r in zip(bad, real(self, paths))]

    monkeypatch.setattr(Exiftool, "read", read)
    source = tmp_path / "in"
    source.mkdir()
    (source / "a broken.jpg").write_bytes(b"\xff\xd8\xff" + b"\x00" * 200)
    shutil.copy2(family["Camera/IMG_0001.JPG"], source)
    result = intake.take_in(library, source)
    went = {one.source.name: one for one in result.of("transferred")}
    assert went["a broken.jpg"].reason.startswith("metadata unreadable: ")
    assert went["a broken.jpg"].destination == "Undated/a broken.jpg"
    assert not went["IMG_0001.JPG"].reason
    states = dict(
        library.database.execute(
            "SELECT file_name, metadata_status || coalesce(': ' || metadata_error, '')"
            " FROM cx_photo JOIN cx_photo_status USING (photo_id)"
        )
    )
    assert states["a broken.jpg"].startswith("error: ") and "ok" in states.values()


def rows_of(library: Library, kind: str) -> int:
    counted = "SELECT count(*) FROM cx_photo WHERE media_kind = ?"
    return int(library.database.execute(counted, (kind,)).fetchone()[0])


def test_every_photo_has_its_thumbnails(
    library: Library, family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(video, "find", lambda: None)  # a computer without FFmpeg
    result = intake.take_in(library, family.folder)
    assert not result.not_drawn and result.clips == 1
    assert result.videos_waiting == rows_of(library, "video") - result.clips
    rows = library.database.execute(
        "SELECT file_path, media_kind, thumbnail_status, thumbnail_spec_version, cx_width, cx_height"
        " FROM cx_photo JOIN cx_photo_status USING (photo_id)"
    ).fetchall()
    for path, kind, status, version, width, height in rows:
        large, small = thumbnails.paths(library.folder, f"{path}.jpg")
        if kind == "video":
            assert (status, version) == ("pending", None) and not large.exists()
            continue
        assert (status, version) == ("ok", thumbnails.VERSION), path
        with Image.open(large) as image:
            assert (width, height) == image.size == SIZE, path
        with Image.open(small) as image:
            assert max(image.size) == 400
    assert not list(library.folder.glob("incoming/*"))


def test_a_photo_that_cannot_be_drawn_comes_in_and_is_said(
    library: Library, tmp_path: Path
) -> None:
    (tmp_path / "bad.jpg").write_bytes(b"\xff\xd8\xff" + b"\0" * 200)
    result = intake.take_in(library, tmp_path / "bad.jpg")
    assert len(result.of("transferred")) == 1
    [(path, why)] = result.not_drawn
    assert path == "Undated/bad.jpg" and "cannot be read" in why
    [(status, said)] = library.database.execute(
        "SELECT thumbnail_status, thumbnail_error FROM cx_photo_status"
    )
    assert status == "error" and said == why
