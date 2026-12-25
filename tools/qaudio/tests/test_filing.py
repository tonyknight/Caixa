"""Which songs are one album, whose it is, and where each file goes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import audio_family as made
import pytest

from qaudio import filing, names, purposes, sound, tags
from qaudio.everyone import Everyone
from qaudio.raw import Raw


def read(path: Path, shows: bool = False) -> filing.Item:
    said = sound.look(path)
    assert said is not None
    return filing.Item(path, 0, 0, said, tags.read(path, said, shows))


def plan(items: list[filing.Item], purpose: str, root: Path, judged: Any = {}) -> filing.Albums:
    everyone = Everyone()
    albums = filing.Albums(everyone, judged=judged)
    filing.meet(items, everyone)
    filing.plan(items, albums, filing.Filing(purposes.known(purpose), everyone, root))
    return albums


@pytest.mark.parametrize("purpose", ["music", "spoken"])
def test_every_file_of_the_family_has_its_place(
    family: made.Family, tmp_path: Path, purpose: str
) -> None:
    folder, files = (family.music, made.MUSIC) if purpose == "music" else (family.radio, made.RADIO)
    wanted = {one.path: one.place for one in files if one.place}
    items = [read(folder / one, purpose == "spoken") for one in wanted]
    for item in items:
        item.ending = Path(wanted[item.path.relative_to(folder).as_posix()] or "").suffix
    plan(items, purpose, tmp_path)
    assert {item.path.relative_to(folder).as_posix(): item.place for item in items} == wanted


def song(path: str = "Songs/a.mp3", **said: Any) -> filing.Item:
    raw = Raw("named")
    for name, value in said.items():
        raw.add(name, *([value] if isinstance(value, str) else value))
    at = Path("/from") / path
    return filing.Item(at, 0, 0, sound.Sound("mp3", "mp3"), tags.make(raw, at.stem))


def places(tmp_path: Path, *songs: filing.Item, judged: Any = {}) -> list[str]:
    plan(list(songs), "music", tmp_path, judged)
    return [one.place for one in songs]


def test_whose_an_album_is(tmp_path: Path) -> None:
    by = lambda *artists: [
        song(f"X/{k}.mp3", ARTIST=one, ALBUM="Rain", TITLE=f"T{k}", TRACKNUMBER=str(k))
        for k, one in enumerate(artists, 1)
    ]
    assert (
        places(tmp_path, *by("Ana Reis", "Ana Reis", "Rui Prado"))[2] == "Ana Reis/Rain/03 T3.mp3"
    )
    assert (
        places(tmp_path, *by("Ana Reis", "Rui Prado"))[0]
        == "Various Artists/Rain/01 Ana Reis - T1.mp3"
    )
    assert (
        places(tmp_path, *by("Ana Reis feat. Rui Prado", "ana reis"))[0]
        == "Ana Reis/Rain/01 T1.mp3"
    )
    assert (
        places(tmp_path, *by(["Rui Prado", "Ana Reis"], ["Rui Prado", "Ana Reis"]))[0]
        == "Rui Prado/Rain/01 T1.mp3"
    )
    said = by("Ana Reis", "Rui Prado", "Olle Brandt")
    said[0].tags.credits.append(tags.Credit("album_artist", "Greta Holm"))  # only one song says it
    assert places(tmp_path, *said)[2] == "Greta Holm/Rain/03 T3.mp3"
    assert places(tmp_path, *by("Ana Reis"), judged={("/from/X", "rain"): None}) == [
        "Various Artists/Rain/01 Ana Reis - T1.mp3"
    ]


def test_one_album_from_two_folders_and_two_of_one_name(tmp_path: Path) -> None:
    rain = lambda folder, **more: song(
        f"{folder}/a.mp3", ARTIST="Ana Reis", ALBUM="Rain", TITLE="Salt", TRACKNUMBER="1", **more
    )
    assert places(
        tmp_path,
        rain("X"),
        song("Y/b.mp3", ARTIST="ANA REIS", ALBUM="rain", TITLE="Fog", TRACKNUMBER="2"),
    ) == [
        "Ana Reis/Rain/01 Salt.mp3",
        "Ana Reis/Rain/02 Fog.mp3",
    ]
    one, two = made.ID["release"], made.ID["group"]
    assert places(
        tmp_path, rain("X", MUSICBRAINZ_ALBUMID=one), rain("Y", MUSICBRAINZ_ALBUMID=two)
    ) == ["Ana Reis/Rain/01 Salt.mp3", "Ana Reis/Rain 2/01 Salt.mp3"]


def test_a_folder_that_is_there_is_used(tmp_path: Path) -> None:
    (tmp_path / "Paper Lanterns, The" / "1976 night ferry").mkdir(parents=True)
    said = song(ARTIST=made.LANTERNS, ALBUM="Night Ferry", TITLE="Salt", DATE="1976")
    assert places(tmp_path, said) == ["Paper Lanterns, The/1976 night ferry/Salt.mp3"]


def test_numbers_and_titles(tmp_path: Path) -> None:
    long = song("X/104 - Fog.mp3", ARTIST="Ana Reis", ALBUM="Rain", TRACKNUMBER="104")
    short = song("X/b.mp3", ARTIST="Ana Reis", ALBUM="Rain", TRACKNUMBER="3", TITLE="Salt")
    assert places(tmp_path, long, short) == [
        "Ana Reis/Rain/104 Fog.mp3",
        "Ana Reis/Rain/003 Salt.mp3",
    ]
    assert filing.credited(["A", "B", "C"], ["D"]) == "A, B & C feat. D"


def test_an_albums_year() -> None:
    year = filing.year_of
    assert year([("1976", "2001", "1976"), ("1976", "2001", "1976")]) == 1976
    assert year([("1976", "2001", "1976"), (None, "2001", "2001")]) == 2001
    assert year([(None, "1981", "1981"), (None, "1982", "1982")]) == 1982
    assert year([(None, None, "1975")]) == 1975 and year([(None, None, None)]) is None


def test_the_name_shown() -> None:
    everyone = Everyone()
    everyone.count(["paper lanterns", "The Paper Lanterns", "THE PAPER LANTERNS"])
    assert everyone.of("Paper Lanterns, The").shown == "The Paper Lanterns"
    everyone.count(["paper lanterns"])
    assert everyone.of("The Paper Lanterns").shown == "paper lanterns"
    number = made.ID["Ana Reis"]
    assert everyone.of("Ana Reis", number) is everyone.of("Reis Ana Maria", number)
    assert everyone.of("Reis Ana Maria").key == names.key("Ana Reis")
