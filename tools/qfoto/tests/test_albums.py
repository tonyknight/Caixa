"""Smart albums and albums: in the database, in `albums.yaml`, and back after a rebuild."""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

import pytest
import yaml
from photo_family import Family

from qfoto import album_changes as change, albums, cli, intake, rebuild
from qfoto.errors import QfotoError
from qfoto.library import Library
from qfoto.scan import scan


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory, family: Family) -> Path:
    root = tmp_path_factory.mktemp("albums") / "library"
    with Library.create(root, time_zone="Europe/Lisbon") as library:
        intake.take_in(library, family.folder)
    return root


@pytest.fixture
def root(whole: Path, tmp_path: Path) -> Path:
    return shutil.copytree(whole, tmp_path / "library", copy_function=shutil.copy2)


def photos_of(library: Library, paths: list[str] | None = None) -> dict[str, int]:
    """Each photo's path and number."""
    return dict(
        library.database.execute("SELECT file_path, photo_id FROM cx_photo ORDER BY file_path")
    )


def outline(library: Library) -> list[Any]:
    """The albums without numbers: `[name, query]`, `[name, [paths]]`, `{folder: [...]}`."""
    paths = {id: path for path, id in photos_of(library).items()}

    def of(entries: list[albums.Entry]) -> list[Any]:
        return [
            (
                {one.name: of(one.holds)}
                if one.kind == "folder"
                else [one.name, one.query or [paths[id] for id in one.photos]]
            )
            for one in entries
        ]

    return of(albums.read(library.database))


def text(root: Path) -> str:
    return (root / ".qfoto/albums.yaml").read_text("utf-8")


def page(root: Path) -> Any:
    said = (root / ".qfoto/gallery/data/albums.js").read_text("utf-8")
    return json.loads(said[len("qfoto.albums(") : -len(");\n")])


def manifest(root: Path) -> Any:
    said = (root / ".qfoto/gallery/data/manifest.js").read_text("utf-8")
    return json.loads(said[len("qfoto.manifest(") : -len(");\n")])


def some(library: Library) -> list[int]:
    """Three photos, not in the order of their numbers."""
    ids = list(photos_of(library).values())
    return [ids[7], ids[2], ids[11]]


def filled(library: Library) -> None:
    """A smart album, a folder with one more and an album, and an album with an awkward name."""
    change.make(library, "smart", "Beaches", query='beach date:1990..1999 -tag:"Not this"')
    _, trips = change.make(library, "folder", "Trips", about="Where we went\nand came back from")
    change.make(library, "smart", "Lisbon", query="place:Lisbon", folder=trips)
    change.make(library, "album", "Summer", photos=some(library), folder=trips)
    change.make(library, "album", "Yes: “São João” #1", photos=some(library)[:1])


def test_each_change_is_in_the_file_and_in_the_gallery(root: Path) -> None:
    with Library.open(root) as library:
        assert manifest(root)["albums"] is None
        assert not (root / ".qfoto/albums.yaml").exists()  # nothing is made of nothing
        filled(library)
        photos = {id: path for path, id in photos_of(library).items()}
        summer = [photos[id] for id in some(library)]
    written = yaml.safe_load(text(root))
    assert [list(one)[0] for one in written] == ["smart album", "folder", "album"]
    assert written[0]["query"] == 'beach date:1990..1999 -tag:"Not this"'
    assert written[1]["about"] == "Where we went\nand came back from"
    assert [line.split(" ", 1)[1] for line in written[1]["holds"][1]["photos"]] == summer
    assert all(len(line.split(" ")[0]) == 16 for line in written[1]["holds"][1]["photos"])
    assert "São João" in text(root)  # as people write it
    assert text(root).startswith("# The smart albums and albums of this photo library")
    shown = page(root)
    assert [(one["kind"], one["name"]) for one in shown[1]["holds"]] == [
        ("smart", "Lisbon"),
        ("album", "Summer"),
    ]
    assert len(shown[1]["holds"][1]["photos"]) == 3
    assert len(manifest(root)["albums"]) == 8


def test_changing_and_ordering(root: Path) -> None:
    with Library.open(root) as library:
        filled(library)
        [beaches, trips, yes] = albums.read(library.database)
        lisbon, summer = trips.holds
        change.change(
            library, ("smart", beaches.id), name="  By the   sea ", query="sea", about="x"
        )
        change.change(library, ("smart", beaches.id), about="")
        change.move(library, ("album", yes.id), trips.id, 1)
        change.move(library, ("smart", lisbon.id), None, 0)
        paths = {id: path for path, id in photos_of(library).items()}
        a, b, c = (paths[id] for id in some(library))
        assert outline(library) == [
            ["Lisbon", "place:Lisbon"],
            ["By the sea", "sea"],
            {"Trips": [[yes.name, [a]], ["Summer", [a, b, c]]]},
        ]
        assert "about: x" not in text(root) and "query: sea" in text(root)
        assert change.take_out(library, summer.id, some(library)[:1]) == 1
        assert change.put_in(library, summer.id, some(library)) == 1
        assert outline(library)[2] == {"Trips": [[yes.name, [a]], ["Summer", [b, c, a]]]}
        change.remove(library, ("folder", trips.id))
        assert outline(library) == [
            ["Lisbon", "place:Lisbon"],
            ["By the sea", "sea"],
            [yes.name, [a]],
            ["Summer", [b, c, a]],
        ]
        change.remove(library, ("album", yes.id))
        change.remove(library, ("smart", lisbon.id))
        assert outline(library) == [["By the sea", "sea"], ["Summer", [b, c, a]]]
        assert len(photos_of(library)) > 30  # no photo went with them
        for one in albums.read(library.database):
            change.remove(library, (one.kind, one.id))
    assert yaml.safe_load(text(root)) is None
    assert manifest(root)["albums"] is None
    assert not (root / ".qfoto/gallery/data/albums.js").exists()


def test_what_cannot_be_is_said_and_nothing_changes(root: Path) -> None:
    with Library.open(root) as library:
        filled(library)
        before, file = outline(library), text(root)
        trips = albums.read(library.database)[1]
        _, inner = change.make(library, "folder", "Inner", folder=trips.id)
        change.remove(library, ("folder", inner))
        lisbon, summer = trips.holds
        for wrong, why in [
            (lambda: change.make(library, "smart", "BEACHES", query="x"), "already a smart album"),
            (lambda: change.make(library, "album", "sao joão", folder=99), "not there any more"),
            (lambda: change.make(library, "album", " "), "needs a name"),
            (lambda: change.make(library, "smart", "Empty", query="  "), "needs a query"),
            (lambda: change.make(library, "box", "Box"), "no such kind"),
            (lambda: change.make(library, "album", "Ghosts", photos=[10**6]), "not in the library"),
            (lambda: change.change(library, ("smart", 99), name="x"), "not there any more"),
            (lambda: change.change(library, ("smart", lisbon.id), name="summer"), "already an alb"),
            (lambda: change.move(library, ("folder", trips.id), trips.id, 0), "into itself"),
            (lambda: change.put_in(library, trips.id, some(library)), "not there any more"),
            (lambda: change.remove(library, ("album", trips.id)), "not there any more"),
        ]:
            with pytest.raises(QfotoError, match=why):
                wrong()
        assert outline(library) == before
        # One name may be in two folders. When a folder goes, the second is given another.
        change.make(library, "album", "Summer")
        change.remove(library, ("folder", trips.id))
        assert [one[0] for one in outline(library)][-3:] == ["Summer", "Lisbon", "Summer 2"]
        assert summer.name in file


def test_a_folder_cannot_be_moved_into_one_it_holds(root: Path) -> None:
    with Library.open(root) as library:
        _, outer = change.make(library, "folder", "Outer")
        _, inner = change.make(library, "folder", "Inner", folder=outer)
        with pytest.raises(QfotoError, match="into itself"):
            change.move(library, ("folder", outer), inner, 0)


def test_all_of_them_are_back_after_a_rebuild(root: Path) -> None:
    with Library.open(root) as library:
        filled(library)
        before, file, shown = outline(library), text(root), page(root)
        entries = [
            (one.name, one.about, one.created)
            for one in albums.everyone(albums.read(library.database))
        ]
    os.remove(root / ".qfoto/data/qfoto.db")
    assert rebuild.rebuild(root).waiting == 0
    with Library.open(root) as library:
        assert outline(library) == before
        assert entries == [
            (one.name, one.about, one.created)
            for one in albums.everyone(albums.read(library.database))
        ]
    assert text(root) == file
    assert [one["name"] for one in page(root)] == [one["name"] for one in shown]


def test_photos_stay_in_their_albums_when_they_are_edited_renamed_or_moved(root: Path) -> None:
    with Library.open(root) as library:
        paths = photos_of(library)
        jpegs = [path for path in paths if path.lower().endswith(".jpg")][:3]
        ids = [paths[path] for path in jpegs]
        change.make(library, "album", "Ours", photos=ids)
        edited, renamed, moved = (root / path for path in jpegs)
        with edited.open("ab") as file:
            file.write(b"\0" * 9)  # after the end of the picture
        os.utime(edited, (time.time(), time.time()))
        renamed.rename(renamed.with_name("Renamed.jpg"))
        (root / "Elsewhere").mkdir()
        moved.rename(root / "Elsewhere" / moved.name)
        scan(library)
        assert albums.read(library.database)[0].photos == ids
        now = outline(library)
        assert now[0][1] == [
            jpegs[0],
            str(Path(jpegs[1]).with_name("Renamed.jpg")),
            f"Elsewhere/{moved.name}",
        ]
    assert "Renamed.jpg" in text(root)  # the file follows
    rebuild.rebuild(root)
    with Library.open(root) as library:
        assert outline(library) == now


def test_photos_that_were_away_are_in_their_albums_again(root: Path, tmp_path: Path) -> None:
    """A folder was on a disk that was not there; the database is made again without it."""
    with Library.open(root) as library:
        filled(library)
        before = outline(library)
        gone = {id: path for path, id in photos_of(library).items()}[some(library)[1]]
    away = tmp_path / "away.jpg"
    shutil.move(root / gone, away)
    assert cli.main(["rebuild", str(root)]) == 0
    with Library.open(root) as library:
        assert [len(one[1]) for one in outline(library)[1]["Trips"]][1] == 2
        assert "not found:" in text(root) and Path(gone).name in text(root)
        # It is remembered through other changes.
        summer = albums.read(library.database)[1].holds[1]
        change.change(library, ("album", summer.id), name="That summer")
        change.make(library, "album", "Another")
        assert Path(gone).name in text(root)
        shutil.move(away, root / gone)
        scan(library)
        again = albums.read(library.database)[1].holds[1]
        assert again.name == "That summer" and len(again.photos) == 3
        assert "not found:" not in text(root)
        [(_, ids)] = [(one[0], one[1]) for one in outline(library)[1]["Trips"][1:]]
        assert sorted(ids) == sorted(before[1]["Trips"][1][1])


def test_a_photo_taken_in_again_joins_too(root: Path, tmp_path: Path, family: Family) -> None:
    with Library.open(root) as library:
        filled(library)
        gone = {id: path for path, id in photos_of(library).items()}[some(library)[0]]
    away = tmp_path / "away"
    away.mkdir()
    shutil.move(root / gone, away / "again.jpg")
    assert rebuild.rebuild(root).waiting == 2  # in two albums
    with Library.open(root) as library:
        intake.take_in(library, away)
        assert len(albums.read(library.database)[1].holds[1].photos) == 3
    assert "not found:" not in text(root)


def test_a_file_written_by_hand(root: Path) -> None:
    with Library.open(root) as library:
        path = next(iter(photos_of(library)))
    (root / ".qfoto/albums.yaml").write_text(
        f"- smart album: One\n  query: beach\n- smart album: one\n  query: 1999\n"
        f"- album: Two\n  photos:\n  - {path}\n",
        "utf-8",
    )
    rebuild.rebuild(root)
    with Library.open(root) as library:
        assert outline(library) == [["One", "beach"], ["one 2", "1999"], ["Two", [path]]]


@pytest.mark.parametrize(
    "wrong",
    [
        "- smart album: [",
        "smart album: One",
        "- One",
        "- smart album: One",
        "- album: x\n  photos: y",
    ],
)
def test_a_file_that_cannot_be_read_stops_a_rebuild_before_it_begins(
    root: Path, wrong: str, capsys: pytest.CaptureFixture[str]
) -> None:
    path = root / ".qfoto/albums.yaml"
    path.write_text(wrong, "utf-8")
    before = (root / ".qfoto/data/qfoto.db").read_bytes()
    assert cli.main(["rebuild", str(root)]) != 0
    assert "albums.yaml" in capsys.readouterr().err
    assert path.read_text("utf-8") == wrong
    assert (root / ".qfoto/data/qfoto.db").read_bytes() == before


def test_photos_that_are_missing_are_not_counted_in_the_gallery(root: Path) -> None:
    with Library.open(root) as library:
        filled(library)
        gone = {id: path for path, id in photos_of(library).items()}[some(library)[1]]
        os.remove(root / gone)
        scan(library)
        assert len(albums.read(library.database)[1].holds[1].photos) == 3
    assert len(page(root)[1]["holds"][1]["photos"]) == 2


def test_a_change_is_whole_or_not_at_all(root: Path) -> None:
    with Library.open(root) as library:
        _, trips = change.make(library, "folder", "Trips")
        change.make(library, "smart", "Lisbon", query="Lisbon", folder=trips)
        one = change.make(library, "smart", "Lisbon", query="place:Lisbon")
        before = text(root)
        with pytest.raises(QfotoError, match="already a smart album called “Lisbon”"):
            change.change(library, one, query="Porto", about="x", to=(trips, 0))
        assert text(root) == before
        change.change(library, one, name="Lisbon too", query="Porto", to=(trips, 0))
        assert outline(library) == [{"Trips": [["Lisbon too", "Porto"], ["Lisbon", "Lisbon"]]}]
