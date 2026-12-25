"""What Apple Music and iTunes know of the songs: added, plays, stars and playlists."""

from __future__ import annotations

import csv
import json
import plistlib
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest

from qaudio import cli, history, importer, listening, scan
from qaudio.errors import QaudioError
from qaudio.rebuild import rebuild
from qaudio.vault import Vault
from test_playlists import entries
from test_scan import song  # noqa: F401  (a fixture)

SONGS = [("Fog", "Quay"), ("Fog", "Rope"), ("Best Of", "Salt"), ("Rain", "Salt"), ("Wind", "Kite")]


@pytest.fixture
def media(tmp_path: Path, song) -> Path:  # type: ignore[no-untyped-def]  # noqa: F811
    folder = tmp_path / "iTunes" / "Media"
    for number, (album, title) in enumerate(SONGS, 1):
        song(folder / "Ana Reis" / album / f"0{number} {title}.mp3", title + album, TIT2=title, TPE1="Ana Reis", TALB=album, TRCK=str(number))  # fmt: skip
    return folder


@pytest.fixture
def vault(tmp_path: Path, media: Path):  # type: ignore[no-untyped-def]
    with Vault.create(tmp_path / "v") as made:
        importer.take_in(made, media)
        yield made


def track(name: str, artist: str = "Ana Reis", **more: Any) -> dict[str, Any]:
    return {"Name": name, "Artist": artist, "Track Type": "File", **{key.replace("_", " "): value for key, value in more.items()}}  # fmt: skip


def library(path: Path, tracks: list[dict[str, Any]], playlists: list[dict[str, Any]] = []) -> Path:
    """A library as those programs write it: its tracks have the numbers 100, 101 …"""
    numbered = {str(n): {"Track ID": n, **one} for n, one in enumerate(tracks, 100)}
    lists = [
        {**one, "Playlist Items": [{"Track ID": n} for n in one.get("Playlist Items", ())]}
        for one in playlists
    ]
    path.write_bytes(plistlib.dumps({"Major Version": 1, "Library Persistent ID": "AB12", "Tracks": numbered, "Playlists": lists}))  # fmt: skip
    return path


def heard(vault: Vault) -> dict[str, tuple[Any, ...]]:
    return {
        path: tuple(said)
        for path, *said in vault.database.execute(
            "SELECT file_path, l.added_at, plays, last_played_at, stars FROM cx_recording JOIN cx_listening l USING (sound_sha256)"
        )
    }


def day(*said: int) -> datetime:
    return datetime(*said)  # type: ignore[arg-type]  # (as plists have them: in UTC, without saying so)


def test_added_plays_and_stars_by_the_place_of_the_file(vault: Vault, media: Path, tmp_path: Path) -> None:  # fmt: skip
    place = "file://localhost" + quote(str(media / "Ana Reis" / "Fog" / "02 Rope.mp3"))
    file = library(
        tmp_path / "Library.xml",
        [
            track("Another name", "Nobody", Location=place, Total_Time=1000, Date_Added=day(2004, 3, 1, 12), Play_Count=57,
                  Play_Date_UTC=day(2019, 5, 1, 20, 30), Rating=80),
            track("Kite", Location="file:///Volumes/Old/Ana%20Reis/Wind/05%20Kite.mp3", Rating=100, Rating_Computed=True),
        ],
    )  # fmt: skip
    length = vault.database.execute("SELECT length_seconds FROM cx_recording WHERE cx_title = 'Rope'").fetchone()[0]  # fmt: skip
    assert abs(length - 1) < 5
    result = history.take(vault, file)
    assert (result.songs, result.found, result.lost) == (2, 2, [])
    assert heard(vault) == {"Ana Reis/Fog/02 Rope.mp3": ("2004-03-01T12:00:00Z", 57, "2019-05-01T20:30:00Z", 4)}  # fmt: skip


def test_by_title_and_artist_when_the_album_or_the_length_agrees(vault: Vault, tmp_path: Path) -> None:  # fmt: skip
    file = library(
        tmp_path / "Library.xml",
        [
            track("salt", "ana réis", Album="Rain", Play_Count=3),
            track("Salt (Remastered 2009)", Album="Best of", Play_Count=2),
            track("Quay", Album="Live in Porto", Total_Time=900_000, Play_Count=9),  # another one
            track("Rope", "Rui Prado", Album="Fog", Play_Count=9),
            track("Kite", Play_Count=0, Total_Time=200_000, Has_Video=True),  # (a film is no song)
            {"Name": "Harbour FM", "Track Type": "URL", "Location": "http://radio.example/live"},
        ],
    )  # fmt: skip
    result = history.take(vault, file)
    assert (result.songs, result.found) == (4, 2)
    assert {path: said[1] for path, said in heard(vault).items()} == {"Ana Reis/Rain/04 Salt.mp3": 3, "Ana Reis/Best Of/03 Salt.mp3": 2}  # fmt: skip
    assert result.lost == ["Ana Reis - Quay (Live in Porto)", "Rui Prado - Rope (Fog)"]
    assert result.log is not None
    with result.log.open(encoding="utf-8", newline="") as opened:
        lines = list(csv.DictReader(opened))
    assert [one["outcome"] for one in lines] == ["found", "found", "not here", "not here"]
    assert lines[2]["reason"] == "Ana Reis - Quay (Live in Porto)" and lines[0]["destination"] == "Ana Reis/Rain/04 Salt.mp3"  # fmt: skip


def test_the_same_library_again_counts_nothing_twice(vault: Vault, tmp_path: Path) -> None:
    first = [
        track("Rope", Album="Fog", Play_Count=5, Rating=40, Date_Added=day(2006, 1, 1), Play_Date_UTC=day(2010, 1, 1)),
        track("Rope", Album="Fog", Play_Count=2, Date_Added=day(2004, 1, 1)),  # it had the song twice
    ]  # fmt: skip
    history.take(vault, library(tmp_path / "a.xml", first))
    rope = "Ana Reis/Fog/02 Rope.mp3"
    assert heard(vault)[rope] == ("2004-01-01T00:00:00Z", 7, "2010-01-01T00:00:00Z", 2)
    history.take(vault, library(tmp_path / "a.xml", first))
    assert heard(vault)[rope][1] == 7
    newer = [track("Rope", Album="Fog", Play_Count=9, Rating=100, Date_Added=day(2006, 1, 1), Play_Date_UTC=day(2011, 1, 1))]  # fmt: skip
    history.take(vault, library(tmp_path / "b.xml", newer))
    assert heard(vault)[rope] == ("2004-01-01T00:00:00Z", 9, "2011-01-01T00:00:00Z", 5)
    # stars that were given here are the owner's last word
    vault.database.execute("UPDATE cx_listening SET stars = 1, stars_given_at = '2026-01-01T00:00:00Z'")  # fmt: skip
    history.take(vault, library(tmp_path / "b.xml", newer))
    assert heard(vault)[rope][3] == 1


def test_it_outlives_a_rebuild(media: Path, tmp_path: Path) -> None:
    file = library(tmp_path / "Library.xml", [track("Rope", Album="Fog", Play_Count=5, Rating=80), track("Kite", Album="Wind", Play_Count=1)])  # fmt: skip
    root = tmp_path / "v"
    with Vault.create(root) as vault:
        importer.take_in(vault, media)
        history.take(vault, file)
        before = heard(vault)
        said = json.loads((vault.folder / "listening.json").read_text("utf-8"))["recordings"]
        assert len(said) == 2 and {"plays": 5, "stars": 4} in said.values()
        sound = next(sound for sound, one in said.items() if one["plays"] == 1)
        (vault.folder / "plays").mkdir()
        (vault.folder / "plays" / "2026.jsonl").write_text(f'{{"sound": "{sound}", "played": "2026-02-01T08:00:00Z"}}\n{{"sound": "{sound}", "pl\n')  # fmt: skip
    rebuild(root)
    with Vault.open(root) as again:
        assert heard(again) == before
        assert again.database.execute("SELECT sound_sha256, played_at FROM cx_play").fetchall() == [(sound, "2026-02-01T08:00:00Z")]  # fmt: skip
        listening.keep(again)
        assert json.loads((root / ".qaudio" / "listening.json").read_text("utf-8"))["recordings"] == said  # fmt: skip


def test_a_vault_that_is_used_where_it_lies(media: Path, tmp_path: Path) -> None:
    root = media / "Ana Reis"
    with Vault.create(root, in_place=True) as vault:
        scan.scan(vault)
        place = "file://" + quote(str(root / "Wind" / "05 Kite.mp3"))
        result = history.take(vault, library(tmp_path / "Library.xml", [track("Kite", "", Location=place, Play_Count=2)]))  # fmt: skip
        assert result.found == 1 and heard(vault)["Wind/05 Kite.mp3"][1] == 2


@pytest.mark.parametrize("content", [b"", b"hello", b"<?xml version='1.0'?><plist><dict/></plist>", b"<plist><array/></plist>"])  # fmt: skip
def test_another_file_is_refused(vault: Vault, tmp_path: Path, content: bytes) -> None:
    (tmp_path / "x.xml").write_bytes(content)
    with pytest.raises(QaudioError, match="library"):
        history.take(vault, tmp_path / "x.xml")


def test_signs_that_xml_does_not_allow(vault: Vault, tmp_path: Path) -> None:
    """iTunes wrote them, from broken tags."""
    file = library(tmp_path / "Library.xml", [track("Rope", Album="Fog", Play_Count=5, Comments="xyz")])  # fmt: skip
    file.write_bytes(file.read_bytes().replace(b"xyz", b"x\x01y&#3;&#x1F;z&#10;"))
    assert history.take(vault, file).found == 1


# --- playlists, and the command ---


def lists(*said: Any) -> list[dict[str, Any]]:
    builtin = [
        {"Name": "Library", "Master": True, "Playlist Persistent ID": "0", "Visible": False, "Playlist Items": [100, 101, 102]},
        {"Name": "Music", "Distinguished Kind": 4, "Playlist Persistent ID": "1", "Playlist Items": [100, 101]},
        {"Name": "Folder", "Folder": True, "Playlist Persistent ID": "2", "Playlist Items": [100, 101]},
        {"Name": "Empty", "Playlist Persistent ID": "3"},
        {"Name": "All gone", "Playlist Persistent ID": "4", "Playlist Items": [102]},
    ]  # fmt: skip
    return builtin + [{"Playlist Persistent ID": f"X{n}", **one} for n, one in enumerate(said)]


TRACKS = [track("Rope", Album="Fog"), track("Kite", Album="Wind"), track("Bell", "Rui Prado", Album="Porto", Total_Time=61_000)]  # fmt: skip


def test_playlists_with_what_is_not_here(vault: Vault, tmp_path: Path) -> None:
    party = {"Name": "Party: 1/2", "Description": "Loud", "Playlist Items": [101, 102, 100, 101, 999]}  # fmt: skip
    smart = {"Name": "Top 25", "Smart Info": b"x", "Smart Criteria": b"y", "Playlist Items": [100]}
    file = library(tmp_path / "Library.xml", TRACKS, lists(party, smart, {**party, "Playlist Items": [100]}))  # fmt: skip
    result = history.take(vault, file)
    assert (result.playlists.changed, result.playlists.lost) == (["Party: 1/2", "Party: 1/2", "Top 25"], 1)  # fmt: skip
    paths = sorted(path.name for path in vault.playlists.iterdir())
    assert paths == ["Party - 1-2 2.json", "Party - 1-2.json", "Top 25.json"]
    said = json.loads((vault.playlists / "Party - 1-2.json").read_text("utf-8"))["playlist"]
    assert said["annotation"] == "Loud"
    assert [one["title"] for one in said["track"]] == ["Kite", "Bell", "Rope", "Kite"]
    assert ["identifier" in one for one in said["track"]] == [True, False, True, True]
    assert said["track"][1] == {"title": "Bell", "creator": "Rui Prado", "album": "Porto", "duration": 61000}  # fmt: skip
    top = json.loads((vault.playlists / "Top 25.json").read_text("utf-8"))["playlist"]
    assert "smart playlist" in top["annotation"]

    # once: what was changed or removed here stays so
    (vault.playlists / "Top 25.json").unlink()
    again = history.take(vault, file)
    assert not again.playlists.changed and again.there == 0
    assert not (vault.playlists / "Top 25.json").exists()


def test_a_playlist_that_is_here_already(vault: Vault, tmp_path: Path) -> None:
    vault.playlists.mkdir(exist_ok=True)
    (vault.playlists / "Boat.json").write_text('{"playlist": {"title": "Boat", "track": [{"title": "Quay"}]}}')  # fmt: skip
    result = history.take(vault, library(tmp_path / "Library.xml", TRACKS, lists({"Name": "boat", "Playlist Items": [100]})))  # fmt: skip
    assert result.there == 1 and entries(vault, "Boat") == ["Ana Reis/Fog/01 Quay.mp3"]


def test_the_command(media: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    file = library(tmp_path / "Library.xml", [{**one, "Play Count": 4} for one in TRACKS], lists({"Name": "Boat", "Playlist Items": [100, 102]}))  # fmt: skip
    root = tmp_path / "v"
    with Vault.create(root) as vault:
        importer.take_in(vault, media)
    assert cli.main(["history", str(file), "--to", str(root)]) == 0
    said = capsys.readouterr().out
    assert "2 of its 3 songs are in this vault" in said and "The other 1 is named" in said
    assert "1 playlist new or changed; 1 song in it not here." in said
    assert "The log:" in said and "Ana Reis" not in said
    page = (root / ".qaudio" / "page" / "data" / "playlists.js").read_text("utf-8")
    assert '"Boat"' in page
    assert cli.main(["history", str(tmp_path / "none.xml"), "--to", str(root)]) == 2
    assert "No such file" in capsys.readouterr().err
