"""Keeping a library in step with its files (Rules, section 6)."""

from __future__ import annotations

import os
import shutil
import unicodedata
from pathlib import Path
from typing import Any, Iterator

import pytest
from dump import dump
from photo_family import Family, video_file

from qfoto import cli, index, intake, metadata, scan, video
from qfoto.exiftool import Exiftool
from qfoto.library import Library

ZONE = "America/New_York"
FEW = {
    "a.jpg": "Faces/face 1.jpg",
    "b.jpg": "Camera/IMG_0001.JPG",
    "c.jpg": "Same name/2/x.jpg",
    "d.jpg": "Same name/3/x.jpg",
    "DSC_0101.JPG": "Sidecars/DSC_0101.JPG",
    "DSC_0101.JPG.xmp": "Sidecars/DSC_0101.JPG.xmp",
}


@pytest.fixture
def library(tmp_path: Path, family: Family) -> Iterator[Library]:
    source = tmp_path / "in"
    source.mkdir()
    for name, file in FEW.items():
        shutil.copy2(family[file], source / name)
    with Library.create(tmp_path / "library", time_zone=ZONE) as opened:
        intake.take_in(opened, source)
        yield opened


def one(library: Library, ask: str, *values: Any) -> Any:
    row = library.database.execute(ask, values).fetchone()
    return row[0] if len(row) == 1 else row


def paths(library: Library) -> dict[int, str]:
    return dict(library.database.execute("SELECT photo_id, file_path FROM cx_photo ORDER BY 1"))


def files(root: Path) -> dict[str, tuple[int, int]]:
    """Every file, with its size and exact time."""
    return {
        str(path.relative_to(root)): (path.stat().st_size, path.stat().st_mtime_ns)
        for path in root.rglob("*")
        if path.is_file()
    }


def thumbnail(library: Library, path: str) -> bytes:
    return (library.thumbnails / "small" / f"{path}.jpg").read_bytes()


def write(file: Path, *tags: str) -> None:
    with Exiftool() as tool:
        tool.write(["-overwrite_original", *tags, str(file)])


def album_of(library: Library, photo_id: int) -> None:
    with library.database:
        library.database.execute(
            "INSERT INTO cx_album (album_id, album_name, album_kind, created_at)"
            " VALUES (1, 'Ours', 'album', '2026-01-01T00:00:00Z')"
        )
        library.database.execute(
            "INSERT INTO cx_album_photo (album_id, photo_id, sort_order, added_at)"
            " VALUES (1, ?, 1, '2026-01-01T00:00:00Z')",
            (photo_id,),
        )


def quiet(report: scan.Report) -> bool:
    """Nothing was found to do."""
    said = (report.added, report.changed, report.moved, report.filed, report.missing)
    return not any((*said, report.found_again, report.failed, report.drawn.made))


# --- the table, row by row ---


def test_nothing_changed_writes_nothing(library: Library) -> None:
    before = files(library.root)
    report = scan.scan(library, workers=2)
    assert quiet(report) and report.log is None
    after = files(library.root)
    own = {path for path in after if path.startswith(".qfoto/data/qfoto.db")}
    assert {p: s for p, s in before.items() if p not in own} == {
        p: s for p, s in after.items() if p not in own
    }
    assert one(library, "SELECT count(*) FROM cx_scan_history") == 1  # every scan is recorded
    assert one(library, "SELECT count(*) FROM cx_import") == 1
    assert cli.scanned(report) == "Nothing has changed."


def test_another_time_and_the_same_bytes_is_only_another_time(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = paths(library)[1]
    os.utime(library.root / path, (1_600_000_000, 1_600_000_000))
    monkeypatch.setattr(metadata, "read", lambda *given: pytest.fail("it was read again"))
    assert quiet(scan.scan(library))
    assert one(library, "SELECT file_modified_at FROM cx_photo WHERE photo_id = 1") == (
        "2020-09-13T12:26:40Z"
    )


def test_an_edited_photo_is_read_and_drawn_again_in_its_row(
    library: Library, family: Family
) -> None:
    path = one(library, "SELECT file_path FROM cx_photo WHERE file_name LIKE '%[042]%'")
    photo_id, sha256, original = one(
        library,
        "SELECT photo_id, file_sha256, original_sha256 FROM cx_photo WHERE file_path = ?",
        path,
    )
    album_of(library, photo_id)
    before = thumbnail(library, path)
    shutil.copy2(family["Camera/IMG_0007.JPG"], library.root / path)
    write(library.root / path, "-XMP-dc:Description=Edited", "-XMP-dc:Subject=new word")
    report = scan.scan(library)
    assert report.changed == [path] and report.drawn.made == 1
    row = one(
        library,
        "SELECT file_path, original_sha256, cx_caption, file_sha256 FROM cx_photo WHERE photo_id = ?",
        photo_id,
    )
    assert row[:3] == (path, original, "Edited") and row[3] != sha256
    assert thumbnail(library, path) != before
    assert one(library, "SELECT photo_id FROM cx_album_photo") == photo_id
    assert "Edited" in (library.gallery / "data/full/0.js").read_text("utf-8")
    assert quiet(scan.scan(library))


def test_what_no_photo_says_any_more_is_not_listed(library: Library) -> None:
    path = library.root / paths(library)[2]
    write(path, "-XMP-dc:Subject=Lisbon", "-XMP-lr:HierarchicalSubject=Places|Portugal|Lisbon")
    scan.scan(library)
    assert one(library, "SELECT count(*) FROM cx_tag WHERE tag_path GLOB 'Places*'") == 3
    write(path, "-XMP:all=")
    scan.scan(library)
    assert one(library, "SELECT count(*) FROM cx_tag WHERE tag_path GLOB 'Places*'") == 0
    assert one(library, "SELECT count(*) FROM cx_keyword WHERE keyword = 'Lisbon'") == 0


def test_a_moved_photo_keeps_everything(library: Library) -> None:
    photo_id, path = next(iter(paths(library).items()))
    album_of(library, photo_id)
    drawn = thumbnail(library, path)
    to = "Best of/A new name.jpg"
    (library.root / "Best of").mkdir()
    os.rename(library.root / path, library.root / to)
    report = scan.scan(library)
    assert report.moved == [(path, to)] and not report.added and not report.missing
    assert paths(library)[photo_id] == to and report.drawn.made == 0
    assert thumbnail(library, to) == drawn
    assert not (library.thumbnails / "small" / f"{path}.jpg").exists()
    assert one(library, "SELECT photo_id FROM cx_album_photo") == photo_id
    assert quiet(scan.scan(library))
    assert report.log is not None and "moved" in report.log.read_text("utf-8")


def test_a_photo_moved_and_edited_is_known_by_its_original(library: Library) -> None:
    photo_id, path = next(iter(paths(library).items()))
    original = one(library, "SELECT original_sha256 FROM cx_photo WHERE photo_id = ?", photo_id)
    os.remove(library.root / path)
    assert scan.scan(library).missing == [path]
    # It comes back from elsewhere, edited by a program that wrote down what it was.
    back = library.root / "Restored.jpg"
    shutil.copy2(library.root / paths(library)[2], back)
    write(back, f"-XMP-qmorig:OriginalSHA256={original}", "-XMP-dc:Description=Back")
    report = scan.scan(library)
    assert report.moved == [(path, "Restored.jpg")] and report.drawn.made == 1
    assert one(
        library,
        "SELECT original_sha256, cx_caption, missing_since FROM cx_photo WHERE photo_id = ?",
        photo_id,
    ) == (original, "Back", None)


def test_the_first_bytes_of_an_edited_photo_bring_it_back(library: Library) -> None:
    """A photo was edited, then lost, and its first version is put back from a backup."""
    photo_id, path = next(iter(paths(library).items()))
    first = (library.root / path).read_bytes()
    write(library.root / path, "-XMP-dc:Description=Edited")
    scan.scan(library)
    os.remove(library.root / path)
    (library.root / "backup.jpg").write_bytes(first)
    assert scan.scan(library).moved == [(path, "backup.jpg")]
    assert paths(library)[photo_id] == "backup.jpg"


def test_a_new_photo_and_a_copy_of_one_that_is_here(library: Library, family: Family) -> None:
    shutil.copy2(family["Saved/drawing.webp"], library.root / "drawing.webp")
    path = paths(library)[1]
    shutil.copy2(library.root / path, library.root / "copy.jpg")
    report = scan.scan(library)
    assert report.added == ["copy.jpg", "drawing.webp"] and report.drawn.made == 2
    assert one(library, "SELECT how, photos_added FROM cx_import WHERE import_id = 2") == (
        *("scan", 2),
    )
    assert one(library, "SELECT import_id FROM cx_scan_history") == 2
    marks = "SELECT count(*), count(DISTINCT original_sha256) FROM cx_photo"
    count, different = one(library, marks)
    assert count == different + 1
    assert (library.root / "copy.jpg").exists()  # where its owner put it


def test_a_photo_that_is_gone_is_kept_and_is_found_again(library: Library) -> None:
    everything = paths(library)
    album_of(library, 1)
    aside = library.root.parent / "aside"
    kept = {name: size for name, size in files(library.folder).items() if "thumbs/" in name}
    pictures = sorted(library.faces.rglob("*.jpg"))
    assert kept and pictures
    aside.mkdir()
    for folder in [one for one in library.root.iterdir() if one.is_dir() and one.name != ".qfoto"]:
        os.rename(folder, aside / folder.name)  # as when a drive is not there
    report = scan.scan(library)
    assert sorted(report.missing) == sorted(everything.values())
    assert paths(library) == everything and one(library, "SELECT count(*) FROM cx_album_photo") == 1
    now = files(library.folder)
    assert {name: size for name, size in now.items() if "thumbs/" in name} == kept
    assert sorted(library.faces.rglob("*.jpg")) == pictures
    assert '"photos":0' in (library.gallery / "data/manifest.js").read_text("utf-8")
    assert quiet(scan.scan(library))  # missing already
    for folder in aside.iterdir():
        os.rename(folder, library.root / folder.name)
    report = scan.scan(library)
    assert sorted(report.found_again) == sorted(everything.values()) and not report.changed
    assert report.drawn.made == 0
    assert one(library, "SELECT count(*) FROM cx_photo WHERE missing_since IS NOT NULL") == 0


def test_a_folder_that_cannot_be_opened_says_nothing_of_its_photos(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    closed = library.root / Path(paths(library)[1]).parent
    real = os.scandir

    def scandir(path: Any) -> Any:
        if Path(path) == closed:
            raise PermissionError(13, "Permission denied")
        return real(path)

    monkeypatch.setattr(os, "scandir", scandir)
    report = scan.scan(library)
    assert report.missing == [] and [why for _, why in report.failed] == ["Permission denied"]


# --- sidecars ---


def test_a_changed_a_new_and_a_removed_sidecar(library: Library) -> None:
    path = one(library, "SELECT file_path FROM cx_sidecar")
    ask = "SELECT cx_caption FROM cx_photo JOIN cx_sidecar USING (photo_id)"
    photo_id = one(library, "SELECT photo_id FROM cx_sidecar")
    write(library.root / path, "-XMP-dc:Description=From the sidecar")
    photo = library.root / one(
        library, "SELECT file_path FROM cx_photo WHERE photo_id = ?", photo_id
    )
    write(photo, "-EXIF:ImageDescription=", "-IPTC:Caption-Abstract=", "-XMP-dc:Description=")
    assert len(scan.scan(library).changed) == 1
    assert one(library, ask) == "From the sidecar"
    os.remove(library.root / path)
    assert len(scan.scan(library).changed) == 1
    assert one(library, "SELECT cx_caption FROM cx_photo WHERE photo_id = ?", photo_id) is None
    photo.with_suffix(".xmp").write_text(
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-synta'
        'x-ns#"><rdf:Description xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/" photoshop:City='
        '"Porto"/></rdf:RDF></x:xmpmeta>',
        "utf-8",
    )
    assert len(scan.scan(library).changed) == 1
    assert one(library, "SELECT cx_city FROM cx_photo WHERE photo_id = ?", photo_id) == "Porto"
    assert quiet(scan.scan(library))


def test_one_sidecar_for_a_photo_and_its_clip(library: Library, family: Family) -> None:
    shutil.copy2(family["Camera/IMG_0007.JPG"], library.root / "IMG_7.JPG")
    shutil.copy2(family["Camera/IMG_0007.MOV"], library.root / "IMG_7.MOV")
    shutil.copy2(family["Sidecars/DSC_0101.JPG.xmp"], library.root / "IMG_7.xmp")
    assert len(scan.scan(library).added) == 2
    assert quiet(scan.scan(library))


# --- videos with a clock that was never set ---


NEVER = "1904:01:01 00:00:00Z"


def filed_by_the_clock(library: Library, source: Path) -> dict[str, str]:
    """Videos brought in by a qfoto that believed every clock: where each is, by the name it had."""
    with pytest.MonkeyPatch.context() as before:
        before.setattr(metadata, "CLOCK_BEGINS", 0)
        found = intake.take_in(library, source, workers=1)
    return {one.source.name: one.destination for one in found.outcomes if one.destination}


def clock(file: Path, *more: str, says: str = NEVER) -> Path:
    video_file(file, None)
    write(file, "-api", "QuickTimeUTC=1", f"-QuickTime:CreateDate={says}", *more)
    return file


def test_a_video_filed_by_a_clock_that_was_never_set_goes_to_undated(tmp_path: Path) -> None:
    source = tmp_path / "in"
    never = clock(source / "MVI_0001.MOV")
    write(never, "-o", f"{never}.xmp", "-XMP-dc:Subject=lake")
    clock(source / "MVI_0002.MOV", "-XMP-exif:DateTimeOriginal=2003:05:06 07:08:09")
    clock(source / "MVI_0003.MOV", says="1965:07:04 16:30:05Z")
    with Library.create(tmp_path / "library", time_zone="UTC") as library:
        was = filed_by_the_clock(library, source)
        assert was["MVI_0001.MOV"].startswith("1904/1 - January/(1904-01-01) 00-00-00 [")
        assert was["MVI_0002.MOV"].startswith("1904/") and was["MVI_0003.MOV"].startswith("1965/")
        ids = {path: photo for photo, path in paths(library).items()}
        others = files(library.root / "1965")
        report = scan.scan(library)
        filed = dict(report.filed)
        assert filed.pop(was["MVI_0001.MOV"]) == "Undated/MVI_0001.MOV"
        assert filed.pop(was["MVI_0002.MOV"]).startswith("2003/5 - May/(2003-05-06) 07-08-09 [")
        assert not filed and not report.failed and files(library.root / "1965") == others
        assert not (library.root / "1904").exists()
        assert (library.root / "Undated/MVI_0001.MOV.xmp").is_file()
        assert paths(library)[ids[was["MVI_0001.MOV"]]] == "Undated/MVI_0001.MOV"  # still the same video
        assert one(library, "SELECT cx_date_taken FROM cx_photo WHERE file_path = 'Undated/MVI_0001.MOV'") is None
        assert thumbnail(library, "Undated/MVI_0001.MOV")
        assert quiet(scan.scan(library))


def test_without_its_log_such_a_video_keeps_the_name_it_got(tmp_path: Path) -> None:
    clock(tmp_path / "in" / "MVI_0001.MOV")
    with Library.create(tmp_path / "library", time_zone=ZONE) as library:
        [was] = filed_by_the_clock(library, tmp_path / "in").values()
        assert was.startswith("1903/12 - December/(1903-12-31) 19-")  # (as it is seen from there)
        shutil.rmtree(library.logs)
        assert scan.scan(library).filed == [(was, f"Undated/{Path(was).name}")]


def test_in_a_folder_of_ones_own_only_its_date_goes(tmp_path: Path) -> None:
    clock(tmp_path / "in" / "MVI_0001.MOV")
    with Library.create(tmp_path / "library", time_zone="UTC") as library:
        [was] = filed_by_the_clock(library, tmp_path / "in").values()
        library.config.file_undated = False
        assert not scan.scan(library).filed
        assert list(paths(library).values()) == [was]
        assert one(library, "SELECT cx_date_taken FROM cx_photo") is None


def test_a_new_video_with_such_a_clock_goes_to_undated(tmp_path: Path) -> None:
    clock(tmp_path / "in" / "MVI_0001.MOV")
    with Library.create(tmp_path / "library", time_zone=ZONE) as library:
        intake.take_in(library, tmp_path / "in")
        assert list(paths(library).values()) == ["Undated/MVI_0001.MOV"]


# --- undated photos ---


def undated(library: Library, family: Family, name: str = "IMG_0003.jpg") -> Path:
    file = library.root / "Undated" / name
    file.parent.mkdir(exist_ok=True)
    shutil.copy2(family["Tags/only xmp.jpg"], file)
    write(file, "-all=")
    report = scan.scan(library)
    assert report.added == [f"Undated/{name}"] and not report.filed
    return file


def test_an_undated_photo_given_a_date_is_filed(library: Library, family: Family) -> None:
    file = undated(library, family)
    photo_id, original = one(
        library,
        "SELECT photo_id, original_sha256 FROM cx_photo WHERE file_path = 'Undated/IMG_0003.jpg'",
    )
    album_of(library, photo_id)
    others = {path: held for path, held in files(library.root).items() if "IMG_0003" not in path}
    write(file, "-EXIF:DateTimeOriginal=1999:12:31 23:59:58")
    file.with_name("IMG_0003.xmp").write_bytes(family["Sidecars/DSC_0101.JPG.xmp"].read_bytes())
    report = scan.scan(library)
    [(old, new)] = report.filed
    assert old == "Undated/IMG_0003.jpg"
    assert new.startswith("1999/12 - December/(1999-12-31) 23-59-58 [") and new.endswith("].jpg")
    assert paths(library)[photo_id] == new and not list(file.parent.glob("IMG*"))
    assert (library.root / new).with_suffix(".xmp").exists()
    assert one(library, "SELECT file_path FROM cx_sidecar WHERE photo_id = ?", photo_id) == (
        new.replace(".jpg", ".xmp")
    )
    assert one(library, "SELECT original_sha256 FROM cx_photo WHERE photo_id = ?", photo_id) == (
        original
    )
    assert one(library, "SELECT photo_id FROM cx_album_photo") == photo_id
    assert thumbnail(library, new)
    after = files(library.root)
    moved = {path for path in others if path not in after or after[path] != others[path]}
    assert not {path for path in moved if not path.startswith(".qfoto")}  # nothing else is touched
    assert quiet(scan.scan(library))


def test_a_name_that_is_taken_is_not_lost_when_filing(library: Library, family: Family) -> None:
    both = [undated(library, family, name) for name in ("one.jpg", "two.jpg")]
    for file in both:  # they have the same original, so the same three digits
        write(file, "-EXIF:DateTimeOriginal=1999:12:31 23:59:58", f"-XMP-dc:Title={file.stem}")
    report = scan.scan(library)
    first, second = [new for _, new in report.filed]
    assert first.endswith("].jpg") and second == first.replace("].jpg", "] 2.jpg")
    with Exiftool() as tool:
        read = tool.read([library.root / first, library.root / second])
    assert [said["XMP-dc:Title"] for said in read] == ["one", "two"]


def test_a_photo_dated_only_to_the_year_keeps_its_name(library: Library, family: Family) -> None:
    write(undated(library, family), "-XMP-photoshop:DateCreated=1975")
    assert scan.scan(library).filed == [
        ("Undated/IMG_0003.jpg", "1975/(1975) IMG_0003.jpg"),
    ]


def test_in_a_folder_qfoto_did_not_make_nothing_is_moved(tmp_path: Path, family: Family) -> None:
    root = tmp_path / "my own photos"
    (root / "Undated").mkdir(parents=True)
    (root / "Trips/2019 Porto").mkdir(parents=True)
    shutil.copy2(family["Camera/IMG_0001.JPG"], root / "Undated/IMG_1.jpg")
    shutil.copy2(family["Camera/IMG_0003.HEIC"], root / "Trips/2019 Porto/IMG_3.HEIC")
    shutil.copy2(family["Camera/IMG_0006.DNG"], root / "Trips/IMG_6.DNG")
    before = files(root)
    with Library.create(root) as library:
        report = scan.scan(library)
        assert sorted(report.added) == [
            *("Trips/2019 Porto/IMG_3.HEIC", "Trips/IMG_6.DNG", "Undated/IMG_1.jpg"),
        ]
        assert not report.filed and report.drawn.made == 3 and not report.drawn.failed
        after = {p: s for p, s in files(root).items() if p in before}
        assert after == before
        assert thumbnail(library, "Trips/2019 Porto/IMG_3.HEIC")
        assert quiet(scan.scan(library))
        library.config.file_undated = True
        assert len(scan.scan(library).filed) == 1


# --- the rest ---


def test_a_newer_reader_reads_every_photo_once(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    whole = dump(library.database)
    with library.database:
        library.database.execute("UPDATE cx_photo_status SET metadata_reader_version = 0")
    assert len(scan.scan(library).changed) == 5
    assert dump(library.database) == whole and quiet(scan.scan(library))


def test_a_video_gets_its_picture_once_ffmpeg_is_there(
    library: Library, family: Family, monkeypatch: pytest.MonkeyPatch
) -> None:
    if video.find() is None:
        pytest.skip("FFmpeg is not installed")
    shutil.copy2(family["Camera/IMG_0007.MOV"], library.root / "clip.MOV")
    with monkeypatch.context() as without:
        without.setattr(video, "find", lambda: None)
        report = scan.scan(library)
        assert report.drawn.videos_waiting == 1 and "FFmpeg" in cli.scanned(report)
    report = scan.scan(library)
    assert report.drawn.made == 1 and report.drawn.videos_waiting == 0


def test_what_is_not_a_photo_is_left_and_said(library: Library, family: Family) -> None:
    (library.root / "notes.txt").write_text("x")
    shutil.copy2(family["Broken/a letter.jpg"], library.root / "letter.jpg")
    (library.root / "index.html").write_text("<p>mine")
    (library.root / "Old.photoslibrary").mkdir()
    shutil.copy2(family["Camera/IMG_0001.JPG"], library.root / "Old.photoslibrary/1.jpg")
    report = scan.scan(library)
    assert sorted(path for path, _ in report.left) == [
        *("Old.photoslibrary", "letter.jpg", "notes.txt"),
    ]
    assert not report.added and (library.root / "index.html").read_text() == "<p>mine"


@pytest.mark.skipif(os.name == "nt", reason="Windows writes such names one way")
def test_a_name_with_its_accents_apart(library: Library, family: Family) -> None:
    """macOS may write `é` as two letters. The photo opens, whichever way it is written."""
    name = unicodedata.normalize("NFD", "Café São.jpg")
    shutil.copy2(family["Saved/drawing.webp"], library.root / name)
    scan.scan(library)
    stored = one(library, "SELECT file_path FROM cx_photo WHERE file_name LIKE 'Caf%'")
    assert (library.root / stored).exists() and thumbnail(library, stored)
    assert quiet(scan.scan(library))


def test_stopping_and_going_on(library: Library, family: Family, unhurried: None) -> None:
    for number in range(40):
        file = library.root / f"new {number}.png"
        file.write_bytes(family["Saved/picture.png"].read_bytes() + bytes([number]))
    report = scan.scan(library, workers=1, cancelled=lambda: True)
    assert report.stopped and 0 < len(report.added) < 40 and "Stopped" in cli.scanned(report)
    first = len(report.added)
    report = scan.scan(library, workers=2)
    assert first + len(report.added) == 40 and not report.stopped and not report.missing
    assert report.drawn.made == 40


def test_a_new_form_of_the_gallery_s_files_is_written_for_all(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    [full] = (library.gallery / "data/full").glob("*.js")
    before = full.read_text("utf-8")
    full.write_text("as an earlier qfoto wrote it")
    assert quiet(scan.scan(library))
    assert full.read_text("utf-8") != before  # (nothing changed: it is not looked at)
    monkeypatch.setattr(index, "VERSION", index.VERSION + 1)
    scan.scan(library)
    assert full.read_text("utf-8") == before


def test_faces_follow_their_photo(library: Library) -> None:
    path = one(library, "SELECT file_path FROM cx_photo JOIN cx_face_region USING (photo_id) JOIN cx_photo_tag USING (photo_id) ORDER BY photo_id LIMIT 1")  # fmt: skip
    before = {file.name for file in library.faces.rglob("*.jpg")}
    assert Path(path).stem + ".jpg" in before
    write(library.root / path, "-RegionInfo=")
    scan.scan(library)
    after = {file.name for file in library.faces.rglob("*.jpg")}
    assert after == before - {Path(path).stem + ".jpg"}


@pytest.mark.parametrize("when", ["before", "after"])
@pytest.mark.parametrize("step", ["naming.place", "rows.move_file", "thumbnails.move"])
def test_filing_cut_off_at_any_step(
    library: Library, family: Family, monkeypatch: pytest.MonkeyPatch, step: str, when: str
) -> None:
    """Whatever was done, the next scan ends it: one photo, its sidecar beside it, filed."""
    file = undated(library, family)
    photo_id = one(library, "SELECT photo_id FROM cx_photo WHERE file_name = 'IMG_0003.jpg'")
    write(file, "-EXIF:DateTimeOriginal=1999:12:31 23:59:58")
    file.with_name("IMG_0003.xmp").write_bytes(family["Sidecars/DSC_0101.JPG.xmp"].read_bytes())
    owner, name = getattr(scan, step.split(".")[0]), step.split(".")[1]
    real = getattr(owner, name)

    def cut_off(*given: Any, **named: Any) -> None:
        if when == "after":
            real(*given, **named)
        raise KeyboardInterrupt

    with monkeypatch.context() as during:
        during.setattr(owner, name, cut_off)
        with pytest.raises(KeyboardInterrupt):
            scan.scan(library)
    report = scan.scan(library)
    assert not report.added and not report.missing and not report.failed
    path = paths(library)[photo_id]
    assert path.startswith("1999/12 - December/(1999-12-31) 23-59-58 [")
    assert thumbnail(library, path) and not file.exists()
    assert (library.root / path).with_suffix(".xmp").exists()
    assert one(library, "SELECT count(*) FROM cx_sidecar WHERE photo_id = ?", photo_id) == 1
    assert quiet(scan.scan(library))
    assert len(list((library.root / "1999").rglob("*.jpg"))) == 1
