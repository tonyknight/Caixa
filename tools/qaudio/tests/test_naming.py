"""Names of files and folders."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from pathlib import Path

import pytest

from qaudio import naming


@pytest.mark.parametrize("text, wanted", {
    "Tin/Drum": "Tin-Drum", "What? A: Song": "What A - Song", 'The "Boat"': "The 'Boat'", "10:15": "10-15", "a\\b|c": "a-b-c",
    "<One>  *Two*": "One Two", "Sa\u0303o": "São", "one\ntwo": "one two",
}.items())  # fmt: skip
def test_signs_some_disks_refuse(text: str, wanted: str) -> None:
    assert naming.inside(text) == wanted


@pytest.mark.parametrize("text, wanted", {
    ".hidden": "_hidden", "Ltd.": "Ltd", "con": "con_", "NUL.a": "NUL.a_", "...": "_", "Constance": "Constance",
}.items())  # fmt: skip
def test_names_of_folders(text: str, wanted: str) -> None:
    assert naming.folder(text) == wanted


def test_long_names_end_at_a_word() -> None:
    name = naming.file("01 " + "lighthouse " * 20, ".flac")
    assert len(name) <= 120 and name.endswith("lighthouse.flac")
    wide = naming.file("海" * 200, ".mp3")
    assert len(wide.encode()) <= 240 and wide.endswith("海.mp3")
    assert all(len(one) <= 120 for one in islice(naming.choices(name), 12))
    assert list(islice(naming.choices("a.mp3"), 3)) == ["a.mp3", "a 2.mp3", "a 3.mp3"]


def test_two_never_take_one_name(tmp_path: Path) -> None:
    for number in range(40):
        (tmp_path / f"{number}").write_text(str(number))
    to = tmp_path / "Boats"
    with ThreadPoolExecutor(8) as pool:
        placed = list(
            pool.map(lambda n: naming.place(tmp_path / f"{n}", to, "Boat.mp3"), range(40))
        )
    assert len({one.name for one in placed}) == 40
    assert {one.read_text() for one in to.iterdir()} == {str(number) for number in range(40)}


def test_as_stored(tmp_path: Path) -> None:
    assert naming.as_stored(tmp_path / "Sa\u0303o" / "a.mp3", tmp_path) == "São/a.mp3"
    with pytest.raises(Exception, match="is not in"):
        naming.as_stored(Path("/elsewhere/a.mp3"), tmp_path)
