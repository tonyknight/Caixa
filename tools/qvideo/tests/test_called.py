"""What names say: a table of examples, with those that mislead."""

from __future__ import annotations

from datetime import date

import pytest

from qvideo import called
from qvideo.dates import Date

NEXT = date.today().year + 1

# name: artist, title, date, guests, notes
MUSIC: dict[str, tuple[str | None, str | None, str | None, list[str], list[str]]] = {
    # the form
    "[The Paper Lanterns] [Night Ferry] [1981]": ("The Paper Lanterns", "Night Ferry", "1981", [], []),
    "[The Paper Lanterns][Night Ferry][1981]": ("The Paper Lanterns", "Night Ferry", "1981", [], []),
    "[The Paper Lanterns] - [Night Ferry] - [1981]": ("The Paper Lanterns", "Night Ferry", "1981", [], []),
    "[The Paper Lanterns] [Night Ferry]": ("The Paper Lanterns", "Night Ferry", None, [], []),
    "[The Paper Lanterns] [Night Ferry] (1981) (Live)": ("The Paper Lanterns", "Night Ferry", "1981", [], ["Live"]),
    "[The Paper Lanterns] [Night Ferry] [Live] [1981] [Remastered]": ("The Paper Lanterns", "Night Ferry", "1981", [], ["Live", "Remastered"]),
    "[The Paper Lanterns] [Night Ferry] [1981-05-02]": ("The Paper Lanterns", "Night Ferry", "1981-05-02", [], []),
    "[The Paper Lanterns] Night Ferry [1981]": ("The Paper Lanterns", "Night Ferry", "1981", [], []),
    "[The Paper Lanterns] - Night Ferry (1981)": ("The Paper Lanterns", "Night Ferry", "1981", [], []),
    "[The Paper Lanterns] (1981) Night Ferry": ("The Paper Lanterns", "Night Ferry", "1981", [], []),
    "[The Paper Lanterns] [Night Ferry] in Porto": ("The Paper Lanterns", "Night Ferry", None, [], ["in Porto"]),
    "[Kettle & Flint] [Salt, Rope & Tar] [2001]": ("Kettle & Flint", "Salt, Rope & Tar", "2001", [], []),
    "[Kettle/Flint, The] [Salt] [2001]": ("Kettle/Flint, The", "Salt", "2001", [], []),
    "[José Árbol] [Canção] [1999]": ("José Árbol", "Canção", "1999", [], []),
    "[The_Paper_Lanterns]_[Night_Ferry]_[1981]": ("The Paper Lanterns", "Night Ferry", "1981", [], []),
    # numbers
    "[Rui Prado] [1999] [2004]": ("Rui Prado", "1999", "2004", [], []),
    "[Rui Prado] [1999]": ("Rui Prado", "1999", None, [], []),
    "[Rui Prado] [1999] [2004] [2005]": ("Rui Prado", "1999", "2004", [], ["2005"]),
    "[311] [Down] [1995]": ("311", "Down", "1995", [], []),
    "[1927] [Glass Hour]": ("1927", "Glass Hour", None, [], []),
    "[Rui Prado] [Salt] [1080]": ("Rui Prado", "Salt", None, [], ["1080"]),
    "[Rui Prado] [Salt] [1889] [%d]" % (NEXT + 1): ("Rui Prado", "Salt", None, [], ["1889", str(NEXT + 1)]),
    f"[Rui Prado] [Salt] [{NEXT}]": ("Rui Prado", "Salt", str(NEXT), [], []),
    "03 [Rui Prado] [Salt]": ("Rui Prado", "Salt", None, [], []),
    "12. [Rui Prado] [Salt]": ("Rui Prado", "Salt", None, [], []),
    # guests
    "[PAPER LANTERNS] [Salt feat. Rui Prado] [1983]": ("PAPER LANTERNS", "Salt", "1983", ["Rui Prado"], []),
    "[PAPER LANTERNS ft. Rui Prado & Ana Cruz] [Salt]": ("PAPER LANTERNS", "Salt", None, ["Rui Prado", "Ana Cruz"], []),
    "[Marta Quill] [Salt (with Rui Prado)] [1983]": ("Marta Quill", "Salt", "1983", ["Rui Prado"], []),
    "[Marta Quill] [Salt (With Strings)]": ("Marta Quill", "Salt (With Strings)", None, [], []),
    "[Marta Quill] [Salt] [feat. Rui Prado] [1983]": ("Marta Quill", "Salt", "1983", ["Rui Prado"], []),
    "[Marta Quill] feat. Rui Prado [Salt] [1983]": ("Marta Quill", "Salt", "1983", ["Rui Prado"], []),
    "[The Paper Lanterns & Rui Prado] [Harbour Lights] [1985] [Live]": ("The Paper Lanterns & Rui Prado", "Harbour Lights", "1985", [], ["Live"]),
    # brackets that are not as they should be
    "[Marta Quill] [Salt [Demo]] [1991]": ("Marta Quill", "Salt [Demo]", "1991", [], []),
    "[Marta Quill] [Salt": ("Marta Quill", "Salt", None, [], []),
    "[Marta Quill] [] [1991]": ("Marta Quill", None, "1991", [], []),
    "[Marta Quill]": ("Marta Quill", None, None, [], []),
    "[] [Salt] [1991]": (None, "Salt", "1991", [], []),
    # nobody
    "[Unknown Artist] [Salt] [1991]": (None, "Salt", "1991", [], []),
    "[Various Artists] [Salt] [1991]": (None, "Salt", "1991", [], []),
    # a dash
    "Marta Quill - Low Tide (1978)": ("Marta Quill", "Low Tide", "1978", [], []),
    "Marta Quill – Undertow [2012]": ("Marta Quill", "Undertow", "2012", [], []),
    "Marta Quill — Undertow (Live) [2012]": ("Marta Quill", "Undertow", "2012", [], ["Live"]),
    "Marta Quill - Undertow (feat. Rui Prado) (2012)": ("Marta Quill", "Undertow", "2012", ["Rui Prado"], []),
    "Marta_Quill_-_Low_Tide_(1978)": ("Marta Quill", "Low Tide", "1978", [], []),
    "03 - Marta Quill - Low Tide": ("Marta Quill", "Low Tide", None, [], []),
    "3 - Marta Quill - Low Tide": ("Marta Quill", "Low Tide", None, [], []),
    "03 Marta Quill - Low Tide": ("Marta Quill", "Low Tide", None, [], []),
    "3. Marta Quill - Low Tide": ("Marta Quill", "Low Tide", None, [], []),
    "50 Cents - Low Tide": ("50 Cents", "Low Tide", None, [], []),
    "Marta Quill - Low Tide 1978": ("Marta Quill", "Low Tide 1978", None, [], []),
    "Marta-Quill": (None, None, None, [], []),
    "12 - Low Tide": (None, "Low Tide", None, [], []),
    # no artist
    "rehearsal": (None, None, None, [], []),
    "Low Tide (1978)": (None, None, "1978", [], []),
    "loose (2)": (None, None, None, [], []),
}  # fmt: skip


@pytest.mark.parametrize("name", MUSIC)
def test_a_name_of_entertainment(name: str) -> None:
    said = called.entertainment(name)
    assert (said.artist, said.title, said.date, said.guests, said.notes) == MUSIC[name]


@pytest.mark.parametrize(
    ("name", "own"),
    [("rehearsal", "rehearsal"), ("loose (2)", "loose (2)"), ("Low Tide (1978)", "Low Tide"), ("03. Low Tide", "Low Tide"),
     ("low_tide", "low_tide"), ("50 ways", "50 ways"), ("1999", "1999")],
)  # fmt: skip
def test_the_title_when_there_is_no_other(name: str, own: str) -> None:
    assert called.entertainment(name).own == own


@pytest.mark.parametrize(
    ("folders", "artist"),
    [(["Marta Quill"], "Marta Quill"), (["1991", "Marta Quill"], "Marta Quill"), (["Music Videos", "1980s"], None), (["[Marta Quill]"], "Marta Quill"),
     (["Marta Quill (1978-1991)"], "Marta Quill"), (["Videos", "Downloads", "Movies", "Unsorted"], None), (["disc 2", "The Paper Lanterns"], "The Paper Lanterns"),
     (["Marta_Quill"], "Marta Quill"), (["Various Artists"], None), (["New Folder 2"], None), (["Rock"], None), ([], None)],
)  # fmt: skip
def test_a_folder_named_after_an_artist(folders: list[str], artist: str | None) -> None:
    assert called.artist_of(folders) == artist


# name: date and time, tags, title
HOME: dict[str, tuple[str | None, list[str], str | None]] = {
    # the form
    "(2004-07-04) 18-30-05 [Ana Cruz]": ("2004-07-04T18:30:05", ["Ana Cruz"], None),
    "(2004-07-04) 18-30-05 (Ana Cruz)": ("2004-07-04T18:30:05", ["Ana Cruz"], None),
    "(2004-07-04) 18-30-05": ("2004-07-04T18:30:05", [], None),
    "(2004-07-04) 18.30.05 [Ana Cruz]": ("2004-07-04T18:30:05", ["Ana Cruz"], None),
    "(2004-07-04) 18-30 [Ana Cruz]": ("2004-07-04T18:30", ["Ana Cruz"], None),
    "(2004-07-04) [Rui Prado] [Lake House] The boat": ("2004-07-04", ["Rui Prado", "Lake House"], "The boat"),
    "(2004-07-04) The boat [Rui Prado] (Lake House)": ("2004-07-04", ["Rui Prado", "Lake House"], "The boat"),
    "(2004-07-04) 18-30-05 [Ana Cruz, Rui Prado]": ("2004-07-04T18:30:05", ["Ana Cruz", "Rui Prado"], None),
    "(2004-07-04) [Ana & Teo] [Rui and Marta]": ("2004-07-04", ["Ana & Teo", "Rui and Marta"], None),
    "(2004-07-04) [José Árbol]": ("2004-07-04", ["José Árbol"], None),
    "(2004-07-04)_18-30-05_[Ana_Cruz]": ("2004-07-04T18:30:05", ["Ana_Cruz"], None),
    "[2004-07-04] 18-30-05 [Ana Cruz]": ("2004-07-04T18:30:05", ["Ana Cruz"], None),
    "2004-07-04 18-30-05 [Ana Cruz]": ("2004-07-04T18:30:05", ["Ana Cruz"], None),
    "2004-07-04 The boat": ("2004-07-04", [], "The boat"),
    "2004.07.04 The boat": ("2004-07-04", [], "The boat"),
    "(2004-07-04 18-30-05) [Ana Cruz]": ("2004-07-04T18:30:05", ["Ana Cruz"], None),
    "(2004-07-04) (18-30-05) [Ana Cruz]": ("2004-07-04T18:30:05", ["Ana Cruz"], None),
    # as far as it is known
    "(1994) Summer at the lake [Ana Cruz]": ("1994", ["Ana Cruz"], "Summer at the lake"),
    "(1994-08) [Teo Cruz]": ("1994-08", ["Teo Cruz"], None),
    "[2004] [12] [Ana Cruz] notes": ("2004", ["Ana Cruz"], "notes"),
    "1994 Summer at the lake": (None, [], "1994 Summer at the lake"),
    "[Ana Cruz]": (None, ["Ana Cruz"], None),
    "Summer at the lake": (None, [], "Summer at the lake"),
    # impossible
    "(2004-02-30) [Ana Cruz]": ("2004-02", ["Ana Cruz"], None),
    "(2004-13-05) [Ana Cruz]": ("2004", ["Ana Cruz"], None),
    "2004-02-30 The boat": ("2004-02", [], "The boat"),
    "(1812) The boat": (None, [], "The boat"),
    f"({NEXT + 1}-01-01) The boat": (None, [], "The boat"),
    "(2004-07-04) 27-70-05 [Ana Cruz]": ("2004-07-04", ["Ana Cruz"], None),
    # no date, year or number is a tag
    "(2004-07-04) 18-30-05 [042] [Ana Cruz]": ("2004-07-04T18:30:05", ["Ana Cruz"], None),
    "(2004-07-04) [Ana Cruz] (2)": ("2004-07-04", ["Ana Cruz"], None),
    "(2004-07-04) [Ana Cruz] [2004-07-05] [2005]": ("2004-07-04", ["Ana Cruz"], None),
    "(2004-07-04) [Ana Cruz] [July 2004] [4 July] [2nd] [18h30] [1080p] [4K]": ("2004-07-04", ["Ana Cruz"], None),
    "(2004-07-04) [Ana Cruz] [IMG_1234]": ("2004-07-04", ["Ana Cruz"], None),
    "(2004-07-04) [4th of July] [June] [2nd birthday] [U2]": ("2004-07-04", ["4th of July", "June", "2nd birthday", "U2"], None),
    "(2004-07-04) [Ana Cruz, 2004, 12] []": ("2004-07-04", ["Ana Cruz"], None),
    # the same tag twice, and one within another
    "(2004-07-04) [Ana Cruz] [ana cruz] [Rui Prado]": ("2004-07-04", ["Ana Cruz", "Rui Prado"], None),
    "(2004-07-04) [Ana Cruz (Lake House)]": ("2004-07-04", ["Ana Cruz", "Lake House"], None),
    # brackets that are not as they should be
    "(2004-07-04 [Ana Cruz]": ("2004-07-04", ["Ana Cruz"], None),
    "(2004-07-04) [Ana Cruz": ("2004-07-04", [], "Ana Cruz"),
    "(2004-07-04, the evening) [Ana Cruz]": ("2004-07-04", ["the evening", "Ana Cruz"], None),
    "(2004-07-04 - 2004-07-10) The boat": ("2004-07-04", [], "The boat"),
    "(1994 was a good year)": (None, ["1994 was a good year"], None),
    # a date elsewhere
    "Summer at the lake (1994)": ("1994", [], "Summer at the lake"),
    "[Ana Cruz] 2004-07-04 The boat": ("2004-07-04", ["Ana Cruz"], "The boat"),
    "The boat 2004-07-04 18-30-05": ("2004-07-04T18:30:05", [], "The boat"),
    "Tapes (1994-1996)": (None, [], "Tapes"),
    "Flight 2004-07": (None, [], "Flight 2004-07"),
    # what phones and programs write
    "VID_20230506_141000": ("2023-05-06T14:10:00", [], None),
    "PXL_20230506_141000123": ("2023-05-06T14:10:00", [], None),
    "20230506_141000 The boat": ("2023-05-06T14:10:00", [], "The boat"),
    "20230506 The boat [Ana Cruz]": ("2023-05-06", ["Ana Cruz"], "The boat"),
    "VID-20230506-WA0012": ("2023-05-06", [], None),
    "WhatsApp Video 2023-05-06 at 14.10.00": ("2023-05-06T14:10:00", [], None),
    "WhatsApp Video 2023-05-06 at 2.10.00 PM (1)": ("2023-05-06T14:10:00", [], None),
    "20231345_141000": (None, [], None),
    "IMG_1234": (None, [], None),
    "IMG_2004": (None, [], None),
    "IMG_E1234 [Ana Cruz]": (None, ["Ana Cruz"], None),
    "MVI_0001": (None, [], None),
    "DSC01234": (None, [], None),
    "GOPR0012": (None, [], None),
    "GX010012": (None, [], None),
    "C0001": (None, [], None),
    "00012": (None, [], None),
    "tape 3": (None, [], "tape 3"),
    "tape_3_the_lake": (None, [], "tape 3 the lake"),
}  # fmt: skip


@pytest.mark.parametrize("name", HOME)
def test_a_name_of_a_home_video(name: str) -> None:
    said = called.home(name)
    assert (said.date and said.date.whole, said.tags, said.title) == HOME[name]


@pytest.mark.parametrize(
    ("folders", "when"),
    [(["1994"], "1994"), (["1994-08"], "1994-08"), (["Summer 1994"], "1994"), (["tapes", "1994"], "1994"), (["tape 3", "(1994-08-14) Regatta"], "1994-08-14"),
     (["1994-1996"], None), (["1990s"], None), (["100APPLE", "DCIM"], None), (["1080"], None), (["1920x1080"], None), (["tapes_1994"], "1994"), ([], None)],
)  # fmt: skip
def test_a_folder_that_says_when(folders: list[str], when: str | None) -> None:
    said = called.date_of(folders)
    assert (said and said.whole) == when


def test_the_number_that_a_vault_puts_behind_a_name() -> None:
    assert called.as_it_came("clip 2", "clip") == "clip"
    assert called.as_it_came("clip 2", "clip 2") == "clip 2"
    assert called.as_it_came("tape 3", "party") == "tape 3"
    long = "é" * 125
    assert called.as_it_came(long[:120] + " 2", long) == long


def test_a_date_that_is_not_there() -> None:
    assert called.date("2004") == Date(2004) and called.date("0004") is None
