"""Playlists are files a person can write; no entry of one is lost."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from audio_family import F, by_id3
from qaudio import importer, playlists, scan, telling
from qaudio.errors import QaudioError
from qaudio.rebuild import rebuild
from qaudio.vault import Vault
from test_scan import song  # noqa: F401  (a fixture)

SONGS = [  # sound, title, artist, album, year, track
    ("a", "Salt", "The Paper Lanterns", "Night Ferry", "1976", "1"),
    ("b", "Salt", "The Paper Lanterns", "Live in Porto", "1981", "1"),
    ("c", "Salt", "Ana Reis", "Fog", "1979", "2"),
    ("d", "Anchor Chain (Remastered 2009)", "Ana Reis", "Fog", "1979", "3"),
    ("e", "Água", "Ana Reis & Olle Brandt", "Fog", "1979", "4"),
    ("f", "Lighthouse (feat. Rui Prado)", "Ana Reis", "Fog", "1979", "5"),
    ("g", "Only One", "Olle Brandt", "Rope", "1990", "1"),
]


@pytest.fixture
def vault(tmp_path: Path, song):  # type: ignore[no-untyped-def]  # noqa: F811
    for sound, title, artist, album, year, track in SONGS:
        song(tmp_path / "from" / album / f"{sound}.mp3", sound, TIT2=title, TPE1=artist, TALB=album, TDRC=year, TRCK=track)  # fmt: skip
    with Vault.create(tmp_path / "v") as made:
        importer.take_in(made, tmp_path / "from")
        yield made


def write(vault: Vault, name: str, *tracks: Any, **said: Any) -> Path:
    path = vault.playlists / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"playlist": {"title": path.stem, **said, "track": tracks}}))
    return path


def entries(vault: Vault, title: str) -> list[str | None]:
    """The files that a playlist's entries are."""
    return [
        path
        for (path,) in vault.database.execute(
            "SELECT r.file_path FROM cx_playlist p JOIN cx_playlist_entry USING (playlist_id) LEFT JOIN cx_recording r USING"
            " (recording_id) WHERE p.title = ? ORDER BY position",
            (title,),
        )
    ]


def by(title: str, creator: str = "", **more: Any) -> dict[str, Any]:
    return {"title": title, **({"creator": creator} if creator else {}), **more}


@pytest.mark.parametrize(
    "track, sound",
    [
        (by("Salt", "The Paper Lanterns"), "a"),  # the earliest
        (by("salt", "paper lanterns", album="live in PORTO"), "b"),
        (by("Salt", "Ana Reis"), "c"),
        (by("Salt", "Nobody"), None),
        (by("Salt"), None),  # whose?
        (by("Salt", album="Fog"), "c"),
        (by("Only One"), "g"),
        (by("Anchor Chain", "Ana Reis"), "d"),
        (by("Anchor Chain (Live)", "Ana Reis"), None),
        (by("Agua", "Ana Reis"), "e"),
        (by("AGUA!", "Olle Brandt and Ana Reis"), "e"),
        (by("Lighthouse", "Reis, Ana feat. Rui Prado"), "f"),
        (by("Lighthouse (feat. Rui Prado)", "Ana Reis"), "f"),
        (by("Lighthouse", "Rui Prado"), "f"),
        ({"location": "../Ana Reis/1979 Fog/02 Salt.mp3"}, "c"),
        ({"location": ["Ana%20Reis/1979%20Fog/02%20Salt.mp3"]}, "c"),
        ({"location": "../../../elsewhere.mp3"}, None),
        ({"location": "https://example.org/02 Salt.mp3", "title": "Nothing"}, None),
    ],
)
def test_an_entry_is_found_by_what_it_says(vault: Vault, track: dict[str, Any], sound: str | None) -> None:  # fmt: skip
    path = write(vault, "One.json", track)
    report = scan.scan(vault).playlists
    assert (report.changed, report.failed, report.lost) == (["One"], [], int(sound is None))
    [found] = entries(vault, "One")
    if sound is None:
        assert found is None and json.loads(path.read_text())["playlist"]["track"] == [track]
        return
    assert found is not None
    wanted = next(one for one in SONGS if one[0] == sound)
    [(title, heard)] = vault.database.execute("SELECT cx_title, sound_sha256 FROM cx_recording WHERE file_path = ?", (found,))  # fmt: skip
    assert title in (wanted[1], wanted[1].split(" (feat")[0]) and f"{wanted[4]} {wanted[3]}/" in found  # fmt: skip
    assert json.loads(path.read_text())["playlist"]["track"] == [{**track, "identifier": f"qaudio:{heard}"}]  # fmt: skip
    assert not scan.scan(vault).playlists  # nothing is left to do


def test_a_corrected_tag_or_a_moved_file_loses_no_entry(vault: Vault) -> None:
    write(vault, "Kept.json", by("Only One", "Olle Brandt"), by("Salt", "Ana Reis"))
    scan.scan(vault)
    by_id3(F("TIT2", "The Only One"), F("TPE1", "Someone Else"))(vault.root / "Olle Brandt/1990 Rope/01 Only One.mp3")  # fmt: skip
    (vault.root / "Ana Reis/1979 Fog/02 Salt.mp3").rename(vault.root / "salt.mp3")
    scan.scan(vault)
    there = ["Olle Brandt/1990 Rope/01 Only One.mp3", "salt.mp3"]
    assert entries(vault, "Kept") == there
    copy = shutil.copytree(vault.root, vault.root.parent / "copy")
    rebuild(copy)
    with Vault.open(copy) as again:
        assert entries(again, "Kept") == there


def test_what_is_not_there_is_found_once_it_is(vault: Vault, tmp_path: Path, song) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    write(vault, "Later.json", by("Not Yet", "Olle Brandt"), by("Only One", "Olle Brandt"))
    assert scan.scan(vault).playlists.lost == 1
    song(tmp_path / "more" / "h.mp3", "h", TIT2="Not Yet", TPE1="Olle Brandt")
    result = importer.take_in(vault, tmp_path / "more")
    assert (result.playlists.changed, result.playlists.lost) == (["Later"], 0)
    assert "1 playlist new or changed." in telling.imported(result, vault.purpose)
    assert entries(vault, "Later")[0] == "Olle Brandt/Not Yet.mp3"
    # a song that is gone for a while keeps its place
    path = vault.root / "Olle Brandt" / "Not Yet.mp3"
    path.rename(tmp_path / "away.mp3")
    scan.scan(vault)
    (tmp_path / "away.mp3").rename(path)
    scan.scan(vault)
    assert entries(vault, "Later")[0] == "Olle Brandt/Not Yet.mp3"


def test_the_file_stays_a_persons_own(vault: Vault) -> None:
    path = write(vault, "Mine.json", by("Salt", "Ana Reis", image="x.jpg", identifier="isrc:ZZABC7600001"), by("Gone", "Nobody"), creator="Me", annotation="For Porto", license="none")  # fmt: skip
    scan.scan(vault)
    said = path.read_text("utf-8")
    inner = json.loads(said)["playlist"]
    assert list(inner) == ["title", "creator", "annotation", "license", "track"]
    assert inner["track"][0]["image"] == "x.jpg"
    assert inner["track"][0]["identifier"][0] == "isrc:ZZABC7600001"
    assert inner["track"][1] == by("Gone", "Nobody")
    assert sum(one.startswith("    {") for one in said.splitlines()) == 2  # a line for each song
    head = vault.database.execute("SELECT title, creator, annotation FROM cx_playlist").fetchall()
    assert [tuple(row) for row in head] == [("Mine", "Me", "For Porto")]


def test_a_query_is_a_playlist(vault: Vault) -> None:
    write(vault, "By hand.json", query="artist:Ana")
    (vault.playlists / "Saved.jspf").write_text(json.dumps({"playlist": {"title": "Saved", "extension": {playlists.APP: [{"query": "year:1979", "sort": "-title"}]}}}))  # fmt: skip
    assert sorted(scan.scan(vault).playlists.changed) == ["By hand", "Saved"]
    said = vault.database.execute("SELECT title, query, sort FROM cx_playlist ORDER BY 1").fetchall()  # fmt: skip
    assert [tuple(row) for row in said] == [("By hand", "artist:Ana", None), ("Saved", "year:1979", "-title")]  # fmt: skip


def test_a_playlist_that_is_removed_or_wrong(vault: Vault) -> None:
    path = write(vault, "One.json", by("Only One"))
    scan.scan(vault)
    path.unlink()
    (vault.playlists / "Broken.json").write_text('{"playlist": {"title": "x", "track": [}}')
    (vault.playlists / "Other.json").write_text("[1, 2]")
    report = scan.scan(vault)
    assert report.playlists.gone == ["One"]
    assert [name for name, _why in report.playlists.failed] == ["Playlists/Broken.json", "Playlists/Other.json"]  # fmt: skip
    said = telling.scanned(report, vault.purpose)
    assert "1 playlist removed." in said and "Playlists/Broken.json: it is no JSON: " in said


@pytest.mark.parametrize("content", [b"\xff\xfe", b"{}", b'{"playlist": []}', b'{"playlist": {}}', b'{"playlist": {"track": {}}}', b'{"playlist": {"track": [1]}}'])  # fmt: skip
def test_what_is_no_playlist_says_why(content: bytes) -> None:
    with pytest.raises(QaudioError):
        playlists.read(content)
