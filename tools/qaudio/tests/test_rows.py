"""What a file says of itself is in the database, and what follows from all of them together."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import audio_family as made

from qaudio import filing, tags
from qaudio.everyone import Everyone
from qaudio.raw import Raw
from qaudio.rows import File, Rows
from qaudio.sound import Sound
from qaudio.vault import Vault

NOW = "2026-12-25T10:00:00.000Z"


def song(number: int, shows: bool = False, **said: Any) -> filing.Item:
    raw = Raw("named")
    for name, value in said.items():
        raw.add(name, *([value] if isinstance(value, str) else value))
    path = Path(f"/from/X/{number}.mp3")
    return filing.Item(
        path,
        0,
        0,
        Sound("mp3", "mp3", [(0, 100)], seconds=61.23456),
        tags.make(raw, path.stem, shows),
    )


def write(vault: Vault, *songs: filing.Item, begin: int = 1) -> Rows:
    everyone = Everyone(vault.database)
    filing.meet(songs, everyone)
    filing.plan(songs, filing.Albums(everyone, vault.database))
    rows = Rows(vault.database, everyone)
    for number, one in enumerate(songs, begin):
        rows.add(
            one,
            File(f"{number}.mp3", 120, 1_700_000_000_123_456_789, "a" * 64, f"{number:064}"),
            None,
            NOW,
        )
    rows.settle()
    return rows


def all_of(vault: Vault, what: str) -> list[Any]:
    return vault.database.execute(what).fetchall()


def test_everything_is_in_its_column(tmp_path: Path) -> None:
    with Vault.create(tmp_path / "v") as vault:
        write(vault, song(1, TITLE="Salt", ARTIST=["Rui Prado", "Ana Reis"], ALBUM="Rain", ALBUMARTIST="The Lanterns", TRACKNUMBER="2/9", DATE="1981-05",
                          ORIGINALDATE="1976", PERFORMER="Olle Brandt (cello)", GENRE="Jazz;Folk", LYRICS="a\nb", LABEL="Quay", PUBLISHER="Pier",
                          ARTISTSORT=["Prado, Rui", "Reis, Ana"], MUSICBRAINZ_ARTISTID=[made.ID["Rui Prado"], made.ID["Ana Reis"]], RELEASETYPE="Live"))  # fmt: skip
        assert all_of(
            vault,
            "SELECT file_path, file_type, file_modified_at, sound_bytes, length_seconds, cx_title, cx_track_number, cx_track_count, cx_date, cx_year, cx_date_released FROM cx_recording",
        ) == [
            (
                "1.mp3",
                "mp3",
                "2023-11-14T22:13:20.123456789Z",
                100,
                61.235,
                "Salt",
                2,
                9,
                "1976",
                1976,
                "1981-05",
            )
        ]
        assert all_of(
            vault,
            "SELECT cx_album, name, of_many_artists, cx_year, cx_label, cx_release_type FROM cx_release JOIN cx_name USING (name_id)",
        ) == [("Rain", "The Lanterns", 0, 1976, "Quay", "live")]
        assert all_of(
            vault, "SELECT role, position, spelling, detail FROM cx_credit ORDER BY role, position"
        ) == [
            ("album_artist", 1, "The Lanterns", None),
            ("artist", 1, "Rui Prado", None),
            ("artist", 2, "Ana Reis", None),
            ("performer", 1, "Olle Brandt", "cello"),
        ]
        assert set(
            all_of(vault, "SELECT name, sort_name, musicbrainz_id IS NOT NULL FROM cx_name")
        ) == {
            ("Rui Prado", "Prado, Rui", 1),
            ("Ana Reis", "Reis, Ana", 1),
            ("The Lanterns", "Lanterns, The", 0),
            ("Olle Brandt", "Olle Brandt", 0),
        }
        assert all_of(vault, "SELECT genres, artists FROM cx_recording_overview") == [
            ("Jazz; Folk", "Rui Prado; Ana Reis")
        ]
        assert all_of(vault, "SELECT lyrics FROM cx_lyrics") == [("a\nb",)]
        assert ("cx_label", "LABEL") in all_of(
            vault, "SELECT field, source_tag FROM cx_value_source"
        )
        assert all_of(vault, "SELECT field, source_tag, losing_value FROM cx_value_conflict") == [
            ("cx_label", "PUBLISHER", "Pier")
        ]


def test_the_spelling_used_most_is_shown(tmp_path: Path) -> None:
    with Vault.create(tmp_path / "v") as vault:
        write(vault, song(1, ARTIST="the lanterns", GENRE="jazz"))
        assert all_of(vault, "SELECT name, sort_name FROM cx_name") == [
            ("the lanterns", "lanterns, the")
        ]
        rows = write(
            vault,
            song(2, ARTIST="The Lanterns", GENRE="Jazz"),
            song(3, ARTIST="The Lanterns", GENRE="Jazz"),
            begin=2,
        )
        assert all_of(vault, "SELECT name, sort_name FROM cx_name") == [
            ("The Lanterns", "Lanterns, The")
        ]
        assert all_of(vault, "SELECT spelling, uses FROM cx_spelling ORDER BY uses") == [
            ("the lanterns", 1),
            ("The Lanterns", 2),
        ]
        assert all_of(vault, "SELECT genre FROM cx_genre") == [("Jazz",)]
        for one in (1, 2, 3):  # said otherwise now
            rows.replace(
                one,
                song(one, ARTIST="Ana Reis"),
                File("x.mp3" if one == 1 else f"{one}.mp3", 1, 0, "b" * 64, "c" * 64),
                NOW,
            )
        rows.settle()
        assert (
            all_of(vault, "SELECT name FROM cx_name") == [("Ana Reis",)]
            and all_of(vault, "SELECT * FROM cx_genre") == []
        )
        assert all_of(vault, "SELECT file_path FROM cx_recording WHERE recording_id = 1") == [
            ("x.mp3",)
        ]


def test_songs_that_come_later_join_their_album(tmp_path: Path) -> None:
    with Vault.create(tmp_path / "v") as vault:
        write(vault, song(1, ARTIST="Ana Reis", ALBUM="Rain", TRACKNUMBER="1", DATE="1981"))
        write(
            vault,
            song(2, ARTIST="ANA REIS", ALBUM="RAIN", TRACKNUMBER="1", DISCNUMBER="2", DATE="1981"),
            begin=2,
        )
        assert all_of(vault, "SELECT cx_album, discs, cx_year FROM cx_release") == [
            ("Rain", 2, 1981)
        ]
        write(
            vault,
            song(3, ARTIST="Ana Reis", ALBUM="Fog"),
            song(4, ARTIST="Rui Prado", ALBUM="Fog"),
            begin=3,
        )
        assert ("Fog", 1, None) in all_of(
            vault, "SELECT cx_album, of_many_artists, name_id FROM cx_release"
        )


def test_written_twice_it_is_the_same(tmp_path: Path) -> None:
    with Vault.create(tmp_path / "v") as vault:
        rows = write(vault, song(1, ARTIST="Ana Reis", ALBUM="Rain"))
        before = list(vault.database.iterdump())
        rows.settle()
        assert list(vault.database.iterdump()) == before
