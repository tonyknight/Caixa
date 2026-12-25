"""The lists of other programs become playlists, but not those that only name an album."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from qaudio import importer, m3u, scan, telling
from qaudio.rebuild import rebuild
from qaudio.vault import Vault
from test_playlists import entries
from test_scan import song  # noqa: F401  (a fixture)


@pytest.fixture
def source(tmp_path: Path, song) -> Path:  # type: ignore[no-untyped-def]  # noqa: F811
    folder = tmp_path / "from"
    for number, (album, title) in enumerate([("Fog", "Quay"), ("Fog", "Rope"), ("Fog", "Água"), ("Rain", "Salt"), ("Wind", "Kite")]):  # fmt: skip
        song(folder / "Music" / album / f"{number:02} {title}.mp3", title, TIT2=title, TPE1="Ana Reis", TALB=album, TRCK=str(number))  # fmt: skip
    return folder


HERE = ["Ana Reis/Rain/03 Salt.mp3", "Ana Reis/Fog/01 Rope.mp3", "Ana Reis/Wind/04 Kite.mp3"]


@pytest.mark.parametrize(
    "lines",
    [
        ["Music/Rain/03 Salt.mp3", "Music/Fog/01 Rope.mp3", "Music/Wind/04 Kite.mp3"],
        ["{0}/Music/Rain/03 Salt.mp3", "file://{0}/Music/Fog/01%20Rope.mp3", "./Music/Wind/04 Kite.mp3"],
        ["C:\\Users\\x\\Rain\\03 Salt.mp3", "\\\\nas\\music\\fog\\01 rope.mp3", "/Volumes/Old/Wind/04 Kite.mp3"],
    ],
)  # fmt: skip
def test_however_a_list_writes_where_a_song_is(source: Path, tmp_path: Path, lines: list[str]) -> None:  # fmt: skip
    (source / "Boat.m3u8").write_text("\ufeff#EXTM3U\r\n" + "\r\n".join(lines).format(source))
    with Vault.create(tmp_path / "v") as vault:
        result = importer.take_in(vault, source)
        assert (result.playlists.changed, result.playlists.lost) == (["Boat"], 0)
        assert entries(vault, "Boat") == HERE
        assert "1 playlist new or changed." in telling.imported(result, vault.purpose)
        [track, *_] = json.loads((vault.playlists / "Boat.json").read_text())["playlist"]["track"]
        assert track["location"] == "../Ana%20Reis/Rain/03%20Salt.mp3" and track["duration"] > 0
        assert (track["title"], track["creator"], track["album"]) == ("Salt", "Ana Reis", "Rain")
        # once, also when it is removed; and the list itself stays
        assert not importer.take_in(vault, source).playlists
        (vault.playlists / "Boat.json").unlink()
        importer.take_in(vault, source)
        assert not (vault.playlists / "Boat.json").exists() and (source / "Boat.m3u8").exists()


def test_what_a_list_says_of_songs_that_are_not_there(source: Path, tmp_path: Path) -> None:
    (source / "old.m3u").write_bytes(
        "#EXTM3U\n#PLAYLIST:Para o João: 1/2\n#EXTINF:241,Rui Prado - Ferry - Night\nD:\\gone\\x.mp3\nMusic/Rain/03 Salt.mp3\nhttp://radio.example/live\n"
        "../01. Bell.mp3\nMusic/Wind/04 Kite.mp3\n".encode("cp1252")
    )
    with Vault.create(tmp_path / "v") as vault:
        result = importer.take_in(vault, source)
        assert (result.playlists.changed, result.playlists.lost) == (["Para o João: 1/2"], 2)
        said = json.loads((vault.playlists / "Para o João - 1-2.json").read_text("utf-8"))[
            "playlist"
        ]
        assert said["track"][0] == {"title": "Ferry - Night", "creator": "Rui Prado", "duration": 241000}  # fmt: skip
        assert said["track"][2] == {"title": "Bell"}
        assert "1 playlist new or changed; 2 songs in it not here." in telling.imported(result, vault.purpose)  # fmt: skip


def test_the_list_of_an_album_is_no_playlist(source: Path, tmp_path: Path) -> None:
    (source / "Music" / "Fog" / "fog.m3u").write_text("00 Quay.mp3\n01 Rope.mp3\n02 Água.mp3\n", "utf-8")  # fmt: skip
    (source / "stream.m3u8").write_text("#EXTM3U\n#EXT-X-VERSION:3\nMusic/Rain/03 Salt.mp3\n")
    (source / "radio.m3u").write_text("http://radio.example/live\n")
    (source / "choice.m3u").write_text("Music/Fog/02 Água.mp3\nMusic/Fog/00 Quay.mp3\nMusic/Rain/03 Salt.mp3\nMusic/Wind/04 Kite.mp3\n", "utf-8")  # fmt: skip
    with Vault.create(tmp_path / "v") as vault:
        assert importer.take_in(vault, source).playlists.changed == ["choice"]


def test_in_a_folder_used_where_it_lies(source: Path) -> None:
    (source / "Boat.m3u").write_text("Music/Rain/03 Salt.mp3\nMusic/Fog/01 Rope.mp3\nMusic/Wind/04 Kite.mp3\n")  # fmt: skip
    (source / "Same.m3u").write_text("./Music/Rain/03 Salt.mp3\nMusic/Fog/01 Rope.mp3\nMusic/Wind/04 Kite.mp3\n")  # fmt: skip
    with Vault.create(source, in_place=True) as vault:
        assert scan.scan(vault).playlists.changed == ["Boat"]
        assert entries(vault, "Boat") == ["Music/Rain/03 Salt.mp3", "Music/Fog/01 Rope.mp3", "Music/Wind/04 Kite.mp3"]  # fmt: skip
        assert not scan.scan(vault)
        (vault.playlists / "Boat.json").unlink()
        assert scan.scan(vault).playlists.gone == ["Boat"]
    rebuild(source)
    with Vault.open(source) as vault:
        assert not scan.scan(vault) and not vault.playlists.joinpath("Boat.json").exists()


def test_a_name_that_is_taken(source: Path, tmp_path: Path) -> None:
    for folder, songs in {"one": "../Music/Rain/03 Salt.mp3\n../Music/Fog/01 Rope.mp3", "two": "../Music/Wind/04 Kite.mp3\n../Music/Fog/01 Rope.mp3"}.items():  # fmt: skip
        (source / folder).mkdir()
        (source / folder / "Mix.m3u").write_text(songs)
    with Vault.create(tmp_path / "v") as vault:
        assert importer.take_in(vault, source).playlists.changed == ["Mix", "Mix"]
        assert len(list(vault.playlists.iterdir())) == 2


def test_lines_of_a_list() -> None:
    name, lines = m3u.read(b"#EXTINF:-1,Title only\na/b.mp3\n#EXTINF:12.5 tvg=x,A - B\nc.mp3\n#comment\n\n03 - Fog.mp3")  # fmt: skip
    assert (name, [(one.title, one.creator, one.length) for one in lines]) == ("", [("Title only", "", None), ("B", "A", 12.5), ("Fog", "", None)])  # fmt: skip
