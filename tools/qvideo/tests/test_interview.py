"""`qvideo` by itself: what it asks, and what it does with the answers."""

from __future__ import annotations

import webbrowser
from pathlib import Path
from typing import Callable

import pytest
from video_family import Family

from qvideo import cli, serve
from qvideo.vault import Vault

IMPORT, OPEN, UPDATE, WHO, EXIT = "1", "2", "3", "4", "5"
MUSIC, HOME = "1", "2"
COPY, MOVE, HERE = "1", "2", "3"
NOW, TRY, NOT = "1", "2", "3"
Say = Callable[..., list[str]]


@pytest.fixture
def say(monkeypatch: pytest.MonkeyPatch) -> Say:
    """Run `qvideo` and give these answers; what was asked. After the last answer the input ends, as with Ctrl-D."""

    def run(*answers: object) -> list[str]:
        left, asked = [str(one) for one in answers], []

        def answer(question: str = "") -> str:
            asked.append(question)
            if not left:
                raise EOFError
            return left.pop(0)

        monkeypatch.setattr("sys.stdin.isatty", lambda: True)
        monkeypatch.setattr("builtins.input", answer)
        assert cli.main([]) == 0
        assert not left, f"never asked for: {left}; it asked {asked}"
        return asked

    return run


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []
    monkeypatch.setattr(webbrowser, "open", lambda page: bool(seen.append(page)) or True)
    return seen


@pytest.fixture
def songs(own_family: Family) -> Path:
    """Two music videos, in a folder with a space in its name."""
    (own_family.root / "Some songs").mkdir()
    return (own_family.music / "1980s").rename(own_family.root / "Some songs/1980s").parent


def many(root: Path) -> int:
    with Vault.open(root, read_only=True) as vault:
        [(count,)] = vault.database.execute("SELECT count(*) FROM cx_video")
    return int(count)


def test_from_nothing_to_a_page_that_plays(
    say: Say, opened: list[str], songs: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, before = tmp_path / "My videos", sorted(songs.rglob("*"))
    #   Enter: import; Enter: music; from; Enter: copy; into; Enter: make it; Enter: now; Enter: open it
    dragged = str(songs).replace(" ", "\\ ")
    asked = say("", "", dragged, "", root, "", "", "", EXIT)
    said = capsys.readouterr().out
    assert "(a new vault for entertainment)" in said and " needed, " in said and "came in." in said
    assert opened == [(root / "index.html").as_uri()]
    assert many(root) and sorted(songs.rglob("*")) == before
    assert not any("workers" in one.lower() for one in [said, *asked])


@pytest.mark.parametrize("end", [[NOT, EXIT], []])
def test_until_it_starts_nothing_is_written(
    say: Say, songs: Path, tmp_path: Path, end: list[str]
) -> None:
    say(IMPORT, MUSIC, songs, COPY, tmp_path / "v", "y", *end)
    assert not (tmp_path / "v").exists()


def test_a_move_has_to_be_said(
    say: Say, own_family: Family, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, file = tmp_path / "Family", own_family.home / "regatta.mp4"
    say(IMPORT, HOME, file, MOVE, root, "y", "", NOW, "n", EXIT)  # an empty line starts no move
    said = capsys.readouterr().out
    assert "the only copy" in said and "1 video came in." in said and "on the same disk" in said
    assert many(root) == 1 and not file.exists()


def test_what_would_happen_can_be_seen_first(
    say: Say, own_family: Family, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    say(IMPORT, HOME, own_family.home / "tapes", COPY, tmp_path / "v", "y", TRY, NOT, EXIT)
    said = capsys.readouterr().out
    assert "->  1994/(1994-08) [Teo Cruz].mp4" in said
    assert "Nothing was written." in said and not (tmp_path / "v").exists()


def test_a_folder_where_it_lies(
    say: Say, own_family: Family, opened: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    root = own_family.home / "phone"
    before = sorted(root.rglob("*.*"))
    say(IMPORT, HOME, root, HERE, "", "", EXIT)
    assert "Nothing else in it is touched" in capsys.readouterr().out
    assert set(before) <= set(root.rglob("*.*")) and many(root) == 3
    assert opened == [(root / "index.html").as_uri()]
    #  asked again, it is brought up to date, and nothing more has to be agreed to
    say(IMPORT, HOME, root, HERE, "n", EXIT)
    assert "Nothing has changed." in capsys.readouterr().out


def test_more_goes_into_the_vault_there_is_and_each_kind_into_its_own(
    say: Say, own_family: Family, songs: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, tapes = tmp_path / "v", own_family.home / "tapes"
    first = [IMPORT, HOME, tapes / "1994/tape 3.avi", COPY, root, "y", NOW, "n"]
    #  the same vault is the usual answer now; and music videos do not go into it
    refused = [IMPORT, MUSIC, songs, COPY, root, tmp_path / "Music", "n"]
    #  who and what the tags are is asked first, and may wait
    say(*first, IMPORT, "", tapes, COPY, "", NOW, "n", "n", *refused)
    said = capsys.readouterr().out
    assert "a vault there, with 1 video." in said and "The vault there is for home videos" in said
    assert many(root) == 3 and not (tmp_path / "Music").exists()


def test_a_folder_with_something_in_it_is_asked_about(
    say: Say, songs: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "Things").mkdir()
    (tmp_path / "Things/letter.txt").write_text("Dear Ana")
    say(IMPORT, MUSIC, songs, COPY, tmp_path / "Things", "", tmp_path / "Things", "y", NOT, EXIT)
    assert "It stays as it is" in capsys.readouterr().out


def test_wrong_answers_are_asked_for_again(
    say: Say, songs: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "empty").mkdir()
    nowhere = [tmp_path / "gone", tmp_path / "empty", tmp_path / "TV Library.tvlibrary", ""]
    say("0", "x", IMPORT, "3", MUSIC, *nowhere, songs, COPY, songs, "", tmp_path / "v", "what", "y", NOT, EXIT)  # fmt: skip
    said = capsys.readouterr().out
    assert "a number from 1 to 5" in said and "There are no videos in" in said
    assert "another program's own library" in said and "That is where it is now" in said
    assert "Please answer y or n." in said


def test_the_player_is_opened(
    say: Say, songs: Path, tmp_path: Path, opened: list[str], monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:  # fmt: skip
    root = tmp_path / "v"
    monkeypatch.setattr(serve.Server, "serve_forever", lambda self: None)
    say(IMPORT, MUSIC, songs, COPY, root, "y", NOW, "n", OPEN, tmp_path / "gone", "", "2", OPEN, "", "", EXIT)  # fmt: skip
    assert opened[0] == (root / "index.html").as_uri() and opened[1].startswith("http://127.0.0.1:")
    assert "There is no folder" in capsys.readouterr().out


def test_a_vault_is_brought_up_to_date_and_gone_through(
    say: Say, own_family: Family, songs: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "all/Family"
    #  what the tags are can be said at once: the one is a person, and the other waits
    say(IMPORT, HOME, own_family.home / "tapes", COPY, root, "y", NOW, "", "p", "q", "n", EXIT)
    said = capsys.readouterr().out
    assert "Say now" not in said and "1 of 2:  Ana Cruz  (1 video: " in said and "2 of 2:  Teo Cruz" in said  # fmt: skip
    (root / "1994/tape 3.avi").unlink()
    say(UPDATE, tmp_path / "all", WHO, root, "s", EXIT)  # the folder around it does as well
    said = capsys.readouterr().out
    assert "1 video missing." in said and "1 of 1:  Teo Cruz" in said
    assert "Ana Cruz: []" in (root / ".qvideo/tags.yaml").read_text("utf-8")
    say(IMPORT, MUSIC, songs, COPY, tmp_path / "all/Music", "y", NOW, "n", WHO, tmp_path / "all", EXIT)  # fmt: skip
    said = capsys.readouterr().out
    assert "Every tag here has its answer." in said and "There is nobody to choose here." in said
