"""What another program may call, used as another program would. What "Using qaudio from another program" promises is tried here."""

from __future__ import annotations

import csv
import json
import os
import plistlib
import re
import shutil
import time
from collections import Counter
from dataclasses import fields
from pathlib import Path
from typing import Any
from urllib.parse import quote
from urllib.request import urlopen

import pytest
from audio_family import Family
from made_up_sources import MadeUp
from qaudio import commands
from qaudio.commands import Back, QaudioError
from test_bring import source  # noqa: F401  (a fixture)
from test_lookup import OTHER, RUI, made  # noqa: F401  (a fixture)

DOCUMENT = Path(__file__).resolve().parents[1] / "docs" / "Using qaudio from another program.md"


@pytest.fixture
def silent(capsys: pytest.CaptureFixture[str]) -> Any:
    yield
    assert capsys.readouterr() == ("", ""), "a call prints nothing"


@pytest.fixture
def radio(own_family: Family, tmp_path: Path) -> Path:
    commands.take_in(tmp_path / "Radio", own_family.radio, purpose="spoken")
    return tmp_path / "Radio"


def files(root: Path) -> set[str]:
    """Everything a person has in a folder."""
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and ".qaudio" not in path.parts and path.name != "index.html"
    }


# --- what the command does ---


def test_taking_in(silent: None, own_family: Family, tmp_path: Path) -> None:
    root, told = tmp_path / "Radio", []
    said = commands.take_in(root, own_family.radio, purpose="spoken", dry_run=True)
    assert said.dry_run and len(said.of("transferred")) == 9 and not root.exists()
    seen = {(one.by, one.year) for one in said.of("transferred")}
    said = commands.take_in(
        root, own_family.radio, purpose="spoken", language="pt", progress=lambda *how: told.append(how)
    )  # fmt: skip
    assert len(said.of("transferred")) == 9 and not said.stopped and said.log and said.log.is_file()
    assert seen == {("".join(one.by), (one.date or "")[:4]) for one in commands.recordings(root)}
    assert {what for what, *_ in told} >= {"reading", "comparing", "copying"}
    assert all(0 < done <= total and isinstance(name, str) for _, total, done, name in told)
    assert "language: pt" in (root / ".qaudio/vault.yaml").read_text("utf-8")
    assert not commands.take_in(root, own_family.radio).of("transferred")
    assert commands.vaults(tmp_path) == [root]
    for wrong in (dict(purpose="films"), dict(colour="blue")):
        with pytest.raises(QaudioError, match="There is no"):
            commands.take_in(tmp_path / "other", own_family.radio, **wrong)
    with pytest.raises(QaudioError, match="There is no"):
        commands.take_in(tmp_path / "other", tmp_path / "nowhere")
    assert not (tmp_path / "other").exists()


def test_a_move(silent: None, own_family: Family, tmp_path: Path) -> None:
    file = own_family.radio / "Kettle/1.mp3"
    commands.take_in(tmp_path / "Radio", file, purpose="spoken", move=True)
    assert not file.exists() and commands.about(tmp_path / "Radio").recordings == 1


def test_a_folder_where_it_lies(silent: None, own_family: Family) -> None:
    root, before = own_family.radio, files(own_family.radio)
    assert len(commands.use_in_place(root, purpose="spoken").added) == 9
    assert files(root) == before and commands.about(root).in_place
    assert not commands.use_in_place(root)  # again: it is brought up to date
    with pytest.raises(QaudioError, match="where it lies"):
        commands.take_in(root, own_family.music)


def test_long_calls_can_be_stopped_and_go_on(silent: None, own_family: Family, tmp_path: Path) -> None:  # fmt: skip
    root = tmp_path / "Radio"
    said = commands.take_in(root, own_family.radio, purpose="spoken", cancelled=lambda: True)
    assert said.stopped
    assert not commands.take_in(root, own_family.radio).stopped
    assert commands.about(root).recordings == 9
    database = root / ".qaudio/data/qaudio.db"
    before = database.read_bytes()
    assert commands.rebuild(root, cancelled=lambda: True).stopped
    assert database.read_bytes() == before
    assert commands.measure(root, workers=1, cancelled=lambda: True).stopped
    told: list[int] = []
    assert commands.measure(root, progress=lambda what, total, done, name: told.append(done)).measured  # fmt: skip
    assert told[-1] and not commands.measure(root).measured


def test_a_scan_and_a_rebuild(silent: None, radio: Path) -> None:
    (radio / "The Harbour Watch/1944/1944 Salvage.mp3").rename(radio / "here.mp3")
    said = commands.scan(radio)
    assert said.moved == [("The Harbour Watch/1944/1944 Salvage.mp3", "here.mp3")]
    assert not commands.scan(radio)
    (radio / ".qaudio/data/qaudio.db").unlink()
    assert len(commands.rebuild(radio).added) == 9 and commands.about(radio).recordings == 9
    with pytest.raises(QaudioError, match="no qaudio vault"):
        commands.scan(radio.parent)


def test_what_apple_music_knows(silent: None, radio: Path, tmp_path: Path) -> None:
    song = {"Track ID": 1, "Name": "The Last Boat", "Artist": "The Harbour Watch", "Track Type": "File", "Play Count": 4, "Rating": 80}  # fmt: skip
    (tmp_path / "Library.xml").write_bytes(plistlib.dumps({"Major Version": 1, "Tracks": {"1": song}, "Playlists": []}))  # fmt: skip
    said = commands.history(radio, tmp_path / "Library.xml")
    assert (said.songs, said.found) == (1, 1)
    [boat] = [one for one in commands.recordings(radio) if one.title == "The Last Boat"]
    assert (boat.plays, boat.stars) == (4, 4.0)


def test_only_one_works_on_a_vault_at_a_time(silent: None, radio: Path) -> None:
    from qaudio.vault import Vault

    with Vault.open(radio):
        with pytest.raises(commands.Busy):
            commands.scan(radio)
        assert commands.about(radio).recordings == 9  # (looking is always possible)


def test_the_player_is_served(silent: None, radio: Path) -> None:
    import threading

    with commands.Server(radio, port=0, read_only=True) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        with urlopen(server.address) as page:
            assert b"qaudio" in page.read()
        server.shutdown()
        thread.join(10)
    assert not thread.is_alive()


# --- who is who ---


def test_looking_up_and_choosing(silent: None, made: MadeUp, source: Any, tmp_path: Path) -> None:  # noqa: F811  # fmt: skip
    root = tmp_path / "w"
    source("Salt", "Rui Prado", "Untitled")
    source("Fog", "Olle Brandtson", "Fog")
    source("Quay", "Olle Brandtsen", "Fog")
    commands.take_in(root, source.folder)
    said = commands.look_up(root)
    assert said.to_check == 1 and not said.stopped
    [one] = commands.to_check(root)
    assert (one.kind, one.name) == ("artist", "Rui Prado")
    assert {who["id"] for who in one.candidates} >= {RUI, OTHER}
    commands.choose(root, "Rui Prado", RUI)
    assert not commands.to_check(root)
    assert commands.look_up(root).found == 1

    [pair] = commands.probable(root)
    assert {pair.one, pair.other} == {"Olle Brandtson", "Olle Brandtsen"}
    commands.different(root, pair.one, pair.other)
    assert not commands.probable(root) and len(commands.everyone(root)) == 3
    commands.same(root, "Olle Brandtson", "Olle Brandtsen")
    [olle] = [one for one in commands.everyone(root) if one.name.startswith("Olle")]
    assert olle.recordings == 2 and set(olle.names) == {"Olle Brandtson", "Olle Brandtsen"}
    commands.choose(root, "Olle Brandtson", None)
    assert "- Olle Brandtson" in (root / ".qaudio/names.yaml").read_text("utf-8")


def test_links_to_another_program(silent: None, radio: Path) -> None:
    show = "The Harbour Watch"
    names = radio / ".qaudio/names.yaml"
    commands.write_links(radio, {show: ["../../People/Watch.html"]}, Back("Caixa", "../index.html"))
    commands.choose(radio, show, "Q42")  # who is meant stays when the links are written again
    commands.write_links(radio, {show: ["https://one.example/"]}, Back("Caixa", "../index.html"))
    [one] = [one for one in commands.everyone(radio) if one.name == show]
    assert one.pages == ("https://www.wikidata.org/wiki/Q42", "https://one.example/")
    page = (radio / ".qaudio/page/data/manifest.js").read_text("utf-8")
    assert '"back":{"name":"Caixa","link":"../index.html"}' in page
    before = names.read_text("utf-8")
    for link in ("javascript:alert(1)", "/etc/passwd", ""):
        with pytest.raises(QaudioError, match="web address"):
            commands.write_links(radio, {show: [link]}, None)
    assert names.read_text("utf-8") == before
    commands.write_links(radio, {show: []}, None)
    [one] = [one for one in commands.everyone(radio) if one.name == show]
    assert one.pages == ("https://www.wikidata.org/wiki/Q42",) and "Caixa" not in names.read_text()


# --- what is in a vault ---


def test_what_a_vault_holds(silent: None, radio: Path) -> None:
    said = commands.about(radio)
    assert (said.title, said.purpose, said.in_place, said.recordings) == ("Radio", "spoken", False, 9)  # fmt: skip
    assert said.seconds > 0 and said.bytes == sum((radio / one.path).stat().st_size for one in commands.recordings(radio))  # fmt: skip
    assert said.page == radio / "index.html" == commands.page(radio) and not said.missing
    shows = [one for one in commands.everyone(radio) if "show" in one.roles]
    assert said.names == len(shows)
    # How many are of when, as much of each date as is known.
    dates = [one.date for one in commands.recordings(radio) if one.date]
    assert said.months == dict(sorted(Counter(date[:7] for date in dates).items()))
    assert said.months["1942-06"] >= 1 and said.years == (int(min(dates)[:4]), int(max(dates)[:4]))
    watch = next(one for one in shows if one.name == "The Harbour Watch")
    assert watch.link == "index.html#show=The%20Harbour%20Watch"
    episodes = commands.recordings(radio, "harbour watch")  # as names are compared
    assert len(episodes) == watch.recordings
    assert [one.date or "" for one in episodes] == sorted(one.date or "" for one in episodes)
    boat = next(one for one in episodes if one.title == "The Last Boat")
    assert (boat.path, boat.date, boat.by) == ("The Harbour Watch/1942/1942-06-17 The Last Boat.mp3", "1942-06-17", ("The Harbour Watch",))  # fmt: skip
    assert re.fullmatch(r"[0-9a-f]{64}", boat.fingerprint)
    assert boat.link == f"index.html#recording={boat.fingerprint[:16]}"
    for one in [*commands.recordings(radio), *commands.everyone(radio)]:
        picture = one.cover if isinstance(one, commands.Recording) else one.picture
        assert picture is None or (radio / picture).is_file()
    assert commands.recordings(radio, "Nobody") == []


def test_the_albums(silent: None, own_family: Family, tmp_path: Path) -> None:
    commands.take_in(tmp_path / "Music", own_family.music)
    root = tmp_path / "Music"
    albums, songs = commands.albums(root), commands.recordings(root)
    assert len(albums) == commands.about(root).albums
    for album in albums:
        assert (
            album.recordings == len([one for one in songs if one.album == album.title])
            or [one.title for one in albums].count(album.title) > 1
        )
        assert album.link.startswith(f"index.html#album={quote(album.title, safe='')}")
        assert ("&artist=" in album.link) == (album.by is not None)
    assert any(album.by is None for album in albums) and any(album.cover for album in albums)


# --- undoing an import ---


def test_an_import_is_taken_back(silent: None, own_family: Family, tmp_path: Path) -> None:
    root, kept = tmp_path / "v", tmp_path / "kept"
    commands.take_in(root, own_family.music / "Night Ferry")
    songs, before = {one.fingerprint for one in commands.recordings(root)}, files(root)
    commands.take_in(root, own_family.music, move=True)
    first, second = commands.imports(root)
    assert (first.how, second.how) == ("copy", "move") and first.source == str(own_family.music / "Night Ferry")  # fmt: skip
    came = commands.recordings(root)
    playlist = {"playlist": {"title": "All", "track": [{"location": [one.path]} for one in came]}}
    (root / "Playlists").mkdir(exist_ok=True)
    (root / "Playlists/All.json").write_text(json.dumps(playlist))
    commands.scan(root)
    folders = {one for one in root.rglob("*") if one.is_dir()}

    said = commands.take_back(root, second.number, kept)
    assert not said.failed and not said.missing and not said.stopped
    assert len(said.taken) == second.recordings == len(came) - len(songs)
    assert {one.fingerprint for one in commands.recordings(root)} == songs
    assert files(root) - files(root / "Playlists") >= before - {"Playlists"}
    assert all(where == kept / path and where.is_file() for path, where in said.taken)
    assert not (root / "Unsorted").exists() and len({one for one in root.rglob("*") if one.is_dir()}) < len(folders)  # fmt: skip
    assert commands.imports(root) == [first]
    assert not commands.scan(root) and commands.about(root).missing == 0
    commands.rebuild(root)
    assert [one.number for one in commands.imports(root)] == [first.number]
    # It can come in again, and is then of that import.
    commands.take_in(root, kept)
    commands.rebuild(root)
    [_, third] = commands.imports(root)
    assert third.recordings == second.recordings and third.number != second.number


def test_what_cannot_be_taken_back(silent: None, radio: Path, tmp_path: Path, own_family: Family) -> None:  # fmt: skip
    [one] = commands.imports(radio)
    with pytest.raises(QaudioError, match="is in the vault"):
        commands.take_back(radio, one.number, radio / "back")
    with pytest.raises(QaudioError, match="Nothing is here"):
        commands.take_back(radio, "x", tmp_path / "back")
    commands.use_in_place(own_family.music)
    [there] = commands.imports(own_family.music)
    with pytest.raises(QaudioError, match="there already"):
        commands.take_back(own_family.music, there.number, tmp_path / "back")


def test_a_stop_and_files_that_are_gone(silent: None, radio: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    from qaudio import undo

    put = undo._put
    monkeypatch.setattr(undo, "BATCH", 2)
    monkeypatch.setattr(undo, "_put", lambda *paths: (time.sleep(0.03), put(*paths))[1])
    [one] = commands.imports(radio)
    gone = commands.recordings(radio)[0].path
    (radio / gone).unlink()
    said = commands.take_back(
        radio, one.number, tmp_path / "back", workers=1, cancelled=lambda: True
    )
    done = len(said.taken) + len(said.missing)
    assert said.stopped and 0 < done < 9
    assert commands.about(radio).recordings == 9 - done
    assert len(files(radio)) == 8 - len(said.taken)  # (one was gone before)
    assert commands.imports(radio)[0].number == one.number
    rest = commands.take_back(radio, one.number, tmp_path / "back")
    assert said.missing + rest.missing == [gone] and not commands.imports(radio)
    assert commands.about(radio).recordings == 0 and files(radio) == set()
    assert commands.take_in(radio, tmp_path / "back").of("transferred")


@pytest.mark.skipif(not os.path.isdir("/dev/shm"), reason="there is no second disk")
def test_taken_back_to_another_disk(silent: None, radio: Path) -> None:
    to = Path("/dev/shm") / f"qaudio test {os.getpid()}"
    if to.parent.stat().st_dev == radio.stat().st_dev:
        pytest.skip("there is no second disk")
    before = {one.path: (radio / one.path).read_bytes() for one in commands.recordings(radio)}
    try:
        [one] = commands.imports(radio)
        commands.take_back(radio, one.number, to)
        assert {path: (to / path).read_bytes() for path in before} == before
        assert files(to) == set(before) and files(radio) == set()
    finally:
        shutil.rmtree(to, ignore_errors=True)


# --- the document ---


def test_the_document_names_every_call_and_every_value() -> None:
    text = DOCUMENT.read_text("utf-8")
    calls = {one for one in commands.__all__ if one[0].islower()} | {"Player", "Server"}
    assert set(re.findall(r"^\| `(\w+)\(", text, re.M)) == calls
    for kind in (commands.About, commands.Someone, commands.Album, commands.Recording, commands.Import, commands.Unsure, commands.Missing, commands.Pair):  # fmt: skip
        [said] = re.findall(rf"^- `{kind.__name__}`: (.*?)(?=^- `|^\*\*|^$)", text, re.M | re.S)
        assert set(re.findall(r"`(\w+)`", said)) >= {one.name for one in fields(kind)}, kind


def test_the_example_of_the_document_runs(own_family: Family, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    [example] = re.findall(r"```python\n(.*?)```", DOCUMENT.read_text("utf-8"), re.S)
    shutil.copytree(own_family.music / "Night Ferry", tmp_path / "from")
    monkeypatch.chdir(tmp_path)
    exec(example.replace("/Volumes/OLD DISK/Music", str(tmp_path / "from")), {})
    said = capsys.readouterr().out
    assert "came in" in said and "index.html#artist=" in said


def test_the_log_of_an_import_is_a_table(radio: Path) -> None:
    [log] = (radio / ".qaudio/logs").glob("*import.csv")
    with open(log, encoding="utf-8", newline="") as file:
        assert {"source", "outcome", "action", "destination", "reason"} <= set(next(csv.DictReader(file)))  # fmt: skip
