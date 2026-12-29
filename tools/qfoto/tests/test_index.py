"""The gallery's data files: what they hold, and that only what changed is written."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import big_library
import pytest

from qfoto import index, words
from qfoto.library import Library

HERE = Path(__file__).resolve().parent


def called(path: Path) -> list[Any]:
    """What a data file hands to the page: `qfoto.name(a, b);` as [name, a, b]."""
    text = path.read_text("utf-8")
    found = re.fullmatch(r"qfoto\.(\w+)\((.*)\);\n", text, re.S)
    assert found, text[:80]
    return [found[1], *json.loads(f"[{found[2]}]")]


@pytest.fixture
def library(tmp_path: Path) -> Any:
    big_library.build(tmp_path, photos=5200, pictures=0)
    with Library.open(tmp_path) as opened:
        yield opened


@pytest.mark.parametrize(
    "text, expected", json.loads((HERE / "photos/words.json").read_text("utf-8"))
)
def test_text_as_it_is_searched(text: str, expected: str) -> None:
    assert words.words(text) == expected


def test_the_pieces_hold_every_photo_once(library: Library) -> None:
    index.write(library)
    data = library.gallery / "data"
    name, manifest = called(data / "manifest.js")
    assert name == "manifest" and manifest["photos"] == 5200
    pieces = [called(data / f"photos-{number}.js") for number, _ in manifest["pieces"]]
    assert [p[1] for p in pieces] == [0, 1] and sum(p[2]["n"] for p in pieces) == 5200
    for _, _, piece in pieces:
        count = piece["n"]
        assert {
            len(piece[c]) for c in ("name", "folder", "date", "shape", "place", "camera", "event")
        } == {count}
        assert len(piece["text"].split("\n")) == count
        assert len(piece["mark"]) == 16 * count and sum(many for _, many in piece["ids"]) == count
        assert sum(piece["people"]) == len(piece["who"]) and sum(piece["tags"]) == len(piece["tag"])


def test_a_photo_can_be_put_back_together(library: Library) -> None:
    index.write(library)
    _, _, piece = called(library.gallery / "data" / "photos-0.js")
    row = 41
    photo = piece["ids"][0][0] + row
    path, mark, city, make, model, event, taken, width, height = library.database.execute(
        "SELECT file_path, original_sha256, cx_city, cx_camera_make, cx_camera_model, cx_event, cx_date_taken,"
        " cx_width, cx_height"
        " FROM cx_photo WHERE photo_id = ?", (photo,),
    ).fetchone()  # fmt: skip
    folder, name = piece["folders"][piece["folder"][row]], piece["name"][row]
    if name.startswith("/"):
        name = f"({taken[:10]}) {taken[11:].replace(':', '-')} [{name[1:]}"
    assert (f"{folder}/" if folder else "") + name == path
    assert piece["shape"][row] == round(1000 * width / height)
    assert piece["mark"][16 * row : 16 * row + 16] == mark[:16]
    place = piece["place"][row]
    assert (piece["places"][place][2] if place >= 0 else None) == city
    assert piece["cameras"][piece["camera"][row]] == [make, model]
    assert (piece["events"][piece["event"][row]] if piece["event"][row] >= 0 else None) == event
    assert str(piece["date"][row]) == re.sub(r"\D", "", taken)
    who = {name for (name,) in library.database.execute(
        "SELECT person_name FROM cx_photo_person JOIN cx_person USING (person_id) WHERE photo_id = ?", (photo,))}  # fmt: skip
    first = sum(piece["people"][:row])
    assert {piece["names"][n] for n in piece["who"][first : first + piece["people"][row]]} == who


def test_dates_keep_what_is_not_known(library: Library) -> None:
    for photo, taken, precision in (
        (1, "1975", "year"),
        (2, "2019-07", "month"),
        (3, "2019-07-05", "day"),
        (4, None, None),
    ):
        library.database.execute(
            "UPDATE cx_photo SET cx_date_taken = ?, cx_date_taken_precision = ? WHERE photo_id = ?",
            (taken, precision, photo),
        )
    index.write(library)
    _, _, piece = called(library.gallery / "data" / "photos-0.js")
    assert piece["date"][:4] == [19750000000000, 20190700000000, 20190705000000, 0]


def test_a_keyword_that_repeats_a_nested_tag_is_not_a_second_tag(library: Library) -> None:
    run = library.database.execute
    run("DELETE FROM cx_photo_keyword"), run("DELETE FROM cx_photo_tag")
    run("INSERT OR IGNORE INTO cx_keyword (keyword) VALUES ('Town 3'), ('lonely'), ('a|b')")
    run(
        "INSERT INTO cx_photo_keyword SELECT 1, keyword_id FROM cx_keyword WHERE keyword IN ('Town 3', 'lonely', 'a|b')"
    )
    run(
        "INSERT INTO cx_photo_tag SELECT 1, tag_id, 'lightroom', tag_path FROM cx_tag WHERE tag_path = 'Places|Spain|Town 3'"
    )
    index.write(library)
    _, _, piece = called(library.gallery / "data" / "photos-0.js")
    assert sorted(piece["paths"][t] for t in piece["tag"][: piece["tags"][0]]) == [
        "Places|Spain|Town 3",
        "a¦b",
        "lonely",
    ]


def test_missing_and_trashed_photos_are_not_shown(library: Library) -> None:
    library.database.execute("UPDATE cx_photo SET missing_since = 'x' WHERE photo_id = 1")
    library.database.execute("UPDATE cx_photo SET trashed_at = 'x' WHERE photo_id = 2")
    index.write(library)
    _, _, piece = called(library.gallery / "data" / "photos-0.js")
    assert piece["ids"][0][0] == 3


def test_everything_a_photo_says_is_in_its_full_piece(library: Library) -> None:
    library.database.execute(
        "INSERT INTO cx_value_conflict VALUES (7, 'cx_caption', 'IPTC:Caption-Abstract', 0, 'Another')"
    )
    index.write(library)
    name, number, photos = called(library.gallery / "data" / "full" / "0.js")
    assert (name, number) == ("full", 0) and set(photos) == {str(n) for n in range(1, 100)}
    seven = photos["7"]
    row = library.database.execute(
        "SELECT file_path, cx_camera_model FROM cx_photo WHERE photo_id = 7"
    ).fetchone()
    assert (seven["file_path"], seven["cx_camera_model"]) == row
    assert seven["conflicts"] == [["cx_caption", "IPTC:Caption-Abstract", 0, "Another"]]


def test_writing_again_writes_nothing_and_a_small_change_writes_little(library: Library) -> None:
    shutil.rmtree(library.gallery)
    first = index.write(library)
    assert first > 50 and index.write(library) == 0
    library.database.execute("UPDATE cx_photo SET cx_caption = 'Changed' WHERE photo_id = 5100")
    assert index.write(library, changed={5100}) == 3  # its piece, its full piece, the manifest
    assert index.write(library) == 0  # and that was all there was to write


def test_pieces_no_longer_needed_go(library: Library) -> None:
    index.write(library)
    library.database.execute("DELETE FROM cx_photo WHERE photo_id >= 5000")
    index.write(library)
    data = library.gallery / "data"
    assert not (data / "photos-1.js").exists() and not (data / "full" / "51.js").exists()


def test_the_page_explains_itself_without_scripts(library: Library) -> None:
    index.write(library)
    page = (library.root / "index.html").read_text("utf-8")
    assert "<noscript>" in page and ".qfoto/data/qfoto.db" in page and library.root.name in page
    for name in re.findall(r'(?:src|href)="([^"]+)"', page):
        assert (
            not name.startswith(("http", "/")) and (library.root / name.split("?")[0]).exists()
        ), name
    assert "{{" not in page and "<script>" not in page and "style=" not in page


def test_a_note_explains_the_folder_to_whoever_finds_it(library: Library) -> None:
    """Plain text, every question in it answered by the database, everything it names there."""
    index.write(library)
    note = library.folder / "README.txt"
    text = note.read_text("utf-8")
    assert "{{" not in text and all(len(line) <= 78 for line in text.splitlines())
    assert library.root.name in text and "2023/7 - July" in text
    for name in re.findall(r"^  ([a-z][\w./]+/?)  ", text, re.M):
        optional = {"people.yaml", "albums.yaml", "thumbs/", "faces/", "logs/"}
        assert (library.folder / name).exists() or name in optional, name
    for name in library.folder.iterdir():  # and nothing there is left unexplained
        assert name.name in text or name.name in {"README.txt", "incoming"}, name
    questions = re.findall(r"^  (SELECT .+?;)$", text, re.M | re.S)
    assert len(questions) >= 5
    for question in questions:
        rows = library.database.execute(question).fetchall()
        assert rows, question
    # Once it is there it is the owner's too.
    note.write_text(text + "\nThe boat in the photos of 1968 is Uncle Rui's.\n", "utf-8")
    index.write(library)
    assert "Uncle Rui" in note.read_text("utf-8")


def test_the_folders_are_described_as_they_are(tmp_path: Path) -> None:
    with Library.create(tmp_path / "simple", tree_style="simple", month_language="pt") as library:
        index.write(library)
        for name in ("index.html", ".qfoto/README.txt"):
            assert "2023/julho" in (library.root / name).read_text("utf-8")


def test_an_index_page_qfoto_did_not_write_is_left_alone(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<p>My own page</p>", "utf-8")
    with Library.create(tmp_path) as library:
        index.write(library)
        assert (tmp_path / "index.html").read_text("utf-8") == "<p>My own page</p>"
        assert (tmp_path / "qfoto.html").is_file()


UPDATED = """
import sys
from pathlib import Path
from qfoto.library import Library
from qfoto import index

package, root = Path(sys.argv[1]), Path(sys.argv[2])
page = package / "gallery"  # an update: a script changed, one is new, one is gone, and so is the page itself
(page / "core.js").write_text("the new one")
(page / "new.js").write_text("new")
(page / "query.js").unlink()
(page / "index.html").write_text("the new page{{scripts}}")
with Library.create(root) as made:
    index.write(made)
"""


def test_updated_while_it_runs_it_writes_its_own_page(tmp_path: Path) -> None:
    """An import runs for hours, and qfoto may be updated meanwhile: all of the page is still of one version."""
    package = Path(index.__file__).parent
    copy = shutil.copytree(package, tmp_path / "src" / "qfoto", ignore=shutil.ignore_patterns("__pycache__"))  # fmt: skip
    root = tmp_path / "Photos"
    environment = os.environ | {"PYTHONPATH": str(copy.parent)}
    subprocess.run([sys.executable, "-c", UPDATED, copy, root], check=True, env=environment)
    app = root / ".qfoto" / "gallery" / "app"
    mine = {one.name: one.read_bytes() for one in (package / "gallery").iterdir() if one.is_file() and one.name != "index.html"}  # fmt: skip
    assert {one.name: one.read_bytes() for one in app.iterdir() if one.is_file()} == mine
    assert (app / "world" / "world.js").is_file()
    page = (root / "index.html").read_text("utf-8")
    assert "the new page" not in page and "app/query.js" in page
