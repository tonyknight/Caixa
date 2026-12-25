"""Text as it is searched, small files in one step, one qaudio at a time, and the log."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from qaudio.errors import Busy
from qaudio.files import write_text
from qaudio.lock import Lock
from qaudio.log import Log
from qaudio.words import fold, words


def test_capitals_accents_and_signs_make_no_difference() -> None:
    assert words("Café del Mar — Vol. 2") == " cafe del mar vol 2"
    assert fold("Ærø") == "aero"
    assert words("!!!") == ""


def test_a_file_that_is_there_already_is_not_written_again(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b.txt"
    assert write_text(path, "olá") is True
    assert write_text(path, "olá") is False
    assert path.read_text(encoding="utf-8") == "olá"
    assert [one.name for one in path.parent.iterdir()] == ["b.txt"]


def test_a_second_qaudio_says_so_and_stops(tmp_path: Path) -> None:
    (tmp_path / "Music" / ".qaudio").mkdir(parents=True)
    held = Lock(tmp_path / "Music" / ".qaudio" / "lock")
    with pytest.raises(Busy, match="Another qaudio is working on .*Music"):
        Lock(tmp_path / "Music" / ".qaudio" / "lock")
    held.release()
    Lock(tmp_path / "Music" / ".qaudio" / "lock").release()


def test_the_log_is_a_table_and_is_made_with_its_first_line(tmp_path: Path) -> None:
    log = Log(tmp_path, "import")
    assert log.path is None
    log.add(source="a.mp3", outcome="taken")
    log.close()
    assert log.path is not None
    with log.path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert [(row["source"], row["outcome"]) for row in rows] == [("a.mp3", "taken")]
