"""`qfoto` by itself: what it asks, and what it does with the answers."""

from __future__ import annotations

import shutil
import sqlite3
import webbrowser
from collections.abc import Callable
from pathlib import Path

import pytest
from photo_family import Family

from qfoto import cli, serve, streets
from qfoto.library import Library

IMPORT, OPEN, ALBUMS, UPDATE, MAPS, EXIT = "1", "2", "3", "4", "5", "6"
COPY, MOVE = "1", "2"
NOW, TRY, NOT = "1", "2", "3"
Say = Callable[..., tuple[int, list[str]]]


@pytest.fixture
def say(monkeypatch: pytest.MonkeyPatch) -> Say:
    """Run `qfoto` and give these answers; the exit status, and what was asked. After the last answer
    the input ends, as with Ctrl-D."""

    def run(*answers: object) -> tuple[int, list[str]]:
        left, asked = [str(one) for one in answers], []

        def answer(question: str = "") -> str:
            asked.append(question)
            if not left:
                raise EOFError
            return left.pop(0)

        monkeypatch.setattr("sys.stdin.isatty", lambda: True)
        monkeypatch.setattr("builtins.input", answer)
        status = cli.main([])
        assert not left, f"never asked for: {left}; it asked {asked}"
        return status, asked

    return run


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    pages: list[str] = []
    monkeypatch.setattr(webbrowser, "open", lambda page: bool(pages.append(page)) or True)
    return pages


@pytest.fixture
def photos(family: Family, tmp_path: Path) -> Path:
    """Five photos in a folder with a space in its name."""
    return Path(shutil.copytree(family["Same name"], tmp_path / "Our photos"))


def files(root: Path) -> list[str]:
    return sorted(p.suffix for p in root.glob("Undated/*"))


def test_an_import_from_the_first_question_to_the_gallery(
    say: Say, opened: list[str], photos: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "library"
    #          Enter: import, where, make it, from, Enter: copy, Enter: usual settings, start, open, bye
    status, asked = say("", root, "", photos, "", "", NOW, "", EXIT)
    assert status == 0
    said = capsys.readouterr().out
    assert "5 photos" in said and "free" in said and "5 files copied" in said
    assert len(files(root)) == 5 and len(list(photos.rglob("*.jpg"))) == 5
    assert opened == [(root / "index.html").as_uri()]
    assert not any("workers" in one.lower() for one in [said, *asked])


@pytest.mark.parametrize("end", [[NOT, EXIT], []])
def test_until_it_starts_nothing_is_written(
    say: Say, photos: Path, tmp_path: Path, end: list[str]
) -> None:
    root = tmp_path / "library"
    assert say(IMPORT, root, "y", photos, COPY, "y", *end)[0] == 0
    assert not root.exists() and len(list(photos.rglob("*.jpg"))) == 5


def test_a_move_has_to_be_said(
    say: Say, photos: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "library"
    say(IMPORT, root, "y", photos, MOVE, "y", "", NOW, "n", EXIT)  # an empty line starts no move
    said = capsys.readouterr().out
    assert "only copy" in said and "5 files moved" in said
    assert len(files(root)) == 5 and not list(photos.rglob("*.jpg"))


def test_what_would_happen_can_be_seen_first(
    say: Say, photos: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "library"
    say(IMPORT, root, "y", photos, COPY, "y", TRY, NOT, EXIT)
    said = capsys.readouterr().out
    assert "->  Undated/x 5.jpg" in said and "5 files would be copied" in said
    assert not root.exists()


def test_more_photos_go_into_the_library_there_is(
    say: Say, photos: Path, family: Family, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "library"
    first = [IMPORT, root, "y", photos, COPY, "y", NOW, "n"]
    #  the same library is the usual answer now; it is there, so nothing is asked about its settings
    say(*first, IMPORT, "", family["Camera/IMG_0001.JPG"], COPY, NOW, "n", EXIT)
    assert "a library there, with 5 photos" in capsys.readouterr().out
    with Library.open(root, read_only=True) as library:
        assert library.database.execute("SELECT count(*) FROM cx_photo").fetchone() == (6,)


def test_the_settings_of_a_new_library(
    say: Say, photos: Path, family: Family, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, source = tmp_path / "library", family["Camera/IMG_0001.JPG"]
    #                                          names, folders, months twice, zone twice, doubles
    own = ["n", "2", "2", "klingon", "pt", "Lisbon", "Europe/Lisbon", "2"]
    say(IMPORT, root, "y", source, COPY, *own, NOW, "n", EXIT)
    assert (root / "2023/julho/IMG_0001.JPG").is_file(), list(root.rglob("*.JPG"))
    with Library.open(root, read_only=True) as library:
        kept = library.config
    assert (kept.naming, kept.tree_style, kept.month_language) == ("original", "simple", "pt")
    assert (kept.time_zone, kept.duplicates) == ("Europe/Lisbon", "keep")


def test_the_month_folders_there_say_their_language(
    say: Say, family: Family, tmp_path: Path
) -> None:
    root = tmp_path / "library"
    (root / "2019/7 - Juli").mkdir(parents=True)
    say(IMPORT, root, family["Camera/IMG_0001.JPG"], COPY, "y", NOW, "n", EXIT)
    assert list((root / "2023/7 - Juli").iterdir())


def test_a_wrong_answer_is_explained_and_asked_again(
    say: Say, photos: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    theirs, package, empty = (
        tmp_path / "t",
        tmp_path / "Photos Library.photoslibrary",
        tmp_path / "e",
    )
    (theirs / ".qfoto").mkdir(parents=True)
    (theirs / ".qfoto/settings.json").write_text("{}")
    package.mkdir()
    empty.mkdir()
    a_file = next(photos.rglob("*.jpg"))
    root = tmp_path / "library"
    wrong_places = ["", theirs, a_file, tmp_path / "typing mistake", "n"]
    wrong_photos = ["", tmp_path / "nowhere", package, empty, root]
    root.mkdir()
    say(
        "9", "import", IMPORT, *wrong_places, root, *wrong_photos, photos, "3", COPY, "y", NOT, EXIT
    )
    said = capsys.readouterr().out
    assert "did not make it" in said and "is a file" in said and "There is no" in said
    assert "Export" in said and "no photos or videos" in said and "in the library itself" in said
    assert not (tmp_path / "typing mistake").exists()


@pytest.mark.parametrize("how", ["dragged", "quoted", "typed", "home"])
def test_a_path_typed_quoted_or_dragged(
    say: Say, photos: Path, tmp_path: Path, how: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    given = {
        "dragged": str(photos).replace(" ", "\\ ") + " ",
        "quoted": f"'{photos}'",
        "typed": str(photos),
        "home": "~/Our photos",
    }[how]
    root = tmp_path / "Ana's library"
    say(IMPORT, root, "y", given, COPY, "y", NOW, "n", EXIT)
    assert len(files(root)) == 5


def test_only_what_concerns_photos_is_said_before_it_starts(
    say: Say, photos: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ask = [IMPORT, tmp_path / "library", "y", photos, COPY, "y", NOT, EXIT]
    for name in (".DS_Store", "notes.txt", "Thumbs.db"):
        (photos / name).write_text("not a photo")
    say(*ask)
    assert "left where" not in capsys.readouterr().out
    (photos / "drawing.psd").write_text("a picture")
    say(*ask)
    assert "1 left where it is: a photo or video qfoto cannot take in" in capsys.readouterr().out


def test_too_little_room_is_said_before_it_starts(
    say: Say,
    photos: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(shutil, "disk_usage", lambda path: shutil._ntuple_diskusage(9, 9, 1000))
    say(IMPORT, tmp_path / "library", "y", photos, COPY, "y", NOT, EXIT)
    assert "not be enough" in capsys.readouterr().out


def test_the_gallery_the_albums_and_bringing_up_to_date(
    say: Say,
    opened: list[str],
    photos: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    served: list[bool] = []
    monkeypatch.setattr(serve.Server, "serve_forever", lambda self: served.append(True))
    #   nothing to open there yet; then a library is made of the photos where they are
    status, _ = say(OPEN, photos, UPDATE, "", "y", OPEN, "", ALBUMS, "", UPDATE, "", EXIT)
    said = capsys.readouterr()
    assert status == 0 and "There is no qfoto library" in said.out
    assert "5 files new" in said.out and "Nothing has changed." in said.out
    assert len(list(photos.rglob("x*.jpg"))) >= 5 and served == [True]
    assert opened[0] == (photos / "index.html").as_uri() and opened[1].startswith("http://")


def test_what_goes_wrong_is_said_and_the_questions_go_on(
    say: Say, photos: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "library"
    Library.create(root).close()
    with sqlite3.connect(root / ".qfoto/data/qfoto.db") as database:
        database.execute("PRAGMA user_version = 99")
    database.close()
    assert say(UPDATE, tmp_path / "nowhere", root, IMPORT, root, photos, COPY, NOW, EXIT)[0] == 0
    said = capsys.readouterr()
    assert (said.out + said.err).count("newer qfoto") == 2


def test_without_exiftool_it_says_so_before_asking(
    say: Say, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", lambda *a, **k: None)
    say(IMPORT, EXIT)
    assert "it is not installed" in capsys.readouterr().out


def test_control_c_ends_it(monkeypatch: pytest.MonkeyPatch) -> None:
    def stop(question: str = "") -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", stop)
    assert cli.main([]) == 130


def test_street_maps_can_be_had_again_turned_off_and_on(
    say: Say,
    photos: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, asked = tmp_path / "library", []
    say(IMPORT, root, "y", photos, COPY, "y", NOW, "n", EXIT)
    monkeypatch.setattr(
        streets, "update", lambda library, **how: (asked.append(how["again"]), streets.Report())[1]
    )
    capsys.readouterr()
    say(MAPS, root, "", MAPS, "", "2", EXIT)
    assert asked == [False, True]
    say(MAPS, root, "3", EXIT)
    with Library.open(root, read_only=True) as library:
        assert not library.config.street_maps
    say(MAPS, root, "n", MAPS, "", "y", EXIT)
    assert asked == [False, True, False]
    with Library.open(root, read_only=True) as library:
        assert library.config.street_maps
