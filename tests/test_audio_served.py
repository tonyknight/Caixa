"""qaudio's player at Caixa's own address (Phase1-QaudioIntegration, D20, D21, R12)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

import pytest
from qaudio import commands
from served_box import Browser, serve

from caixa import audio, web
from caixa.service import Service
from caixa.vaults import player

MUSIC = "Our music #1; 100%"  # (a name with everything that means something in an address, or in a policy)
AT = quote(MUSIC, safe="")
WHEN = "2026-12-20T10:00:00.000Z"


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory, audio_vaults: Path) -> Path:
    home = tmp_path_factory.mktemp("served")
    service = Service(roots=[home])
    service.box_create(str(home / "Box"), name="Our box", owner="Maria Costa")
    service.close()
    commands.copy_vault(audio_vaults / "Songs", home / "Box" / "Audio" / MUSIC)
    commands.copy_vault(audio_vaults / "Old Time Radio", home / "Box" / "Audio" / "Old Time Radio")
    commands.page_above(home / "Box" / "Audio")
    return home / "Box"


@pytest.fixture
def box(made: Path, tmp_path: Path) -> Path:
    return shutil.copytree(made, tmp_path / "Box")


@pytest.fixture
def browser(box: Path) -> Iterator[Browser]:
    yield from serve(box, read_only=False)


@pytest.fixture
def reader(box: Path) -> Iterator[Browser]:
    yield from serve(box, read_only=True)


def policy(headers: dict[str, str]) -> dict[str, str]:
    said = headers["content-security-policy"]
    return dict(f"{part.strip()} ".split(" ", 1) for part in said.split(";"))


def tell(
    browser: Browser, asked: Any, vault: str = AT, **headers: str
) -> tuple[int, dict[str, Any]]:
    sent = {
        "Content-Type": "application/json",
        "Origin": f"http://127.0.0.1:{browser.port}",
        **{name.replace("_", "-"): value for name, value in headers.items()},
    }
    sent = {name: value for name, value in sent.items() if value}
    body = asked if isinstance(asked, bytes) else json.dumps(asked).encode()
    status, _, said = browser.ask("POST", f"/box/Audio/{vault}/.qaudio/changes", body, sent)
    try:
        return status, json.loads(said)
    except ValueError:
        return status, {"text": said.decode()}


def test_the_player_s_page_lets_in_its_own_scripts_and_no_others(browser: Browser) -> None:
    here = f"http://127.0.0.1:{browser.port}/box/Audio/"
    data = f"{here}{AT}/.qaudio/page/data/"
    for page, scripts in {
        "": [
            f"{here}.qaudio/page/",
            f"{here}.qaudio/library.js",
            f"{here}Old%20Time%20Radio/.qaudio/page/data/",
            data,
        ],
        f"{AT}/": [f"{here}{AT}/.qaudio/page/"],
    }.items():
        status, headers, body = browser.ask("GET", f"/box/Audio/{page}index.html")
        assert status == 200 and headers["content-type"].startswith("text/html")
        assert sorted(policy(headers)["script-src"].split()) == sorted(scripts)
        assert (
            "unsafe" not in headers["content-security-policy"]
            and "sha256" not in headers["content-security-policy"]
        )
        assert b'<meta name="qaudio-served" content="changes" data-around>' in body
        found = re.findall(rb'src="([^"]+\.js[^"]*)"', body)
        assert found
        for script in found:
            status, headers, _ = browser.ask("GET", f"/box/Audio/{page}{script.decode()}")
            assert status == 200 and headers["content-type"].startswith("text/javascript")
            assert headers["x-content-type-options"] == "nosniff"


def test_no_other_page_is_let_in_more(browser: Browser, box: Path) -> None:
    (box / "index.html").write_text("<html><head></head><body>The box</body></html>")
    (box / "Audio" / MUSIC / "mine.html").write_text(
        "<html><head></head><body>A page of mine</body></html>"
    )
    (box / "Audio" / "Letters").mkdir()
    (box / "Audio" / "Letters" / "index.html").write_text(
        "<html><head></head><body>No vault</body></html>"
    )
    for path in ("index.html", f"Audio/{AT}/mine.html", "Audio/Letters/index.html"):
        status, headers, body = browser.ask("GET", f"/box/{path}")
        assert status == 200 and headers["content-security-policy"] == web.box_csp()
        assert b"qaudio-served" not in body
    assert ".qaudio" not in web.box_csp() and ".qaudio" not in web.APP_CSP


def test_every_song_plays_and_can_be_moved_through(browser: Browser, box: Path) -> None:
    songs = commands.recordings(box / "Audio" / MUSIC)
    kinds = set()
    for song in songs:
        status, headers, body = browser.ask(
            "GET", f"/box/Audio/{AT}/{quote(song.path)}", headers={"Range": "bytes=10-19"}
        )
        file = (box / "Audio" / MUSIC / song.path).read_bytes()
        assert (
            status == 206
            and body == file[10:20]
            and headers["content-range"] == f"bytes 10-19/{len(file)}"
        )
        assert "content-disposition" not in headers
        kinds.add(headers["content-type"])
    assert kinds == {"audio/mpeg", "audio/mp4", "audio/flac"}  # (the same on every computer)
    cover = next(one.cover for one in songs if one.cover)
    assert browser.ask("GET", f"/box/Audio/{AT}/{cover}")[1]["content-type"] == "image/jpeg"


def test_what_is_private_of_a_vault_is_not_given(browser: Browser) -> None:
    assert set(audio.OPEN) == set(commands.OPEN) and player.LARGEST == commands.LARGEST_CHANGE
    for path in (
        "data/qaudio.db",
        "Data/qaudio.db",
        "vault.yaml",
        "names.yaml",
        "logs",
        "imports.jsonl",
        "page/../data/qaudio.db",
    ):
        assert browser.ask("GET", f"/box/Audio/{AT}/.qaudio/{path}")[0] in (403, 404), path
    assert browser.ask("GET", f"/box/Audio/{AT}/.QAUDIO/data/qaudio.db")[0] in (403, 404)


def test_what_a_person_does_is_kept_in_the_vault(browser: Browser, box: Path) -> None:
    root = box / "Audio" / MUSIC
    song = next(one for one in commands.recordings(root) if one.stars is None)
    mark = song.fingerprint[:16]
    status, said = tell(browser, {"stars": {mark: [WHEN, 4]}, "plays": [[mark, WHEN]]})
    assert status == 200 and said["refused"] == []
    now = next(one for one in commands.recordings(root) if one.fingerprint == song.fingerprint)
    assert (now.stars, now.plays) == (4, song.plays + 1)
    # one that is put there by hand is on the page the next time it is asked for
    lists = root / "Playlists"
    (lists / "By hand.json").write_text(
        json.dumps({"playlist": {"title": "By hand", "track": [{"identifier": f"qaudio:{mark}"}]}}),
        encoding="utf-8",
    )
    before = commands.about(root).playlists
    browser.ask("GET", "/box/Audio/index.html")
    assert commands.about(root).playlists == before + 1
    status, said = tell(browser, {"missing": True}, "Old%20Time%20Radio")
    assert status == 200 and set(said["missing"]) == {"photo", "text"}


def test_only_the_player_changes_anything(browser: Browser, box: Path) -> None:
    root = box / "Audio" / MUSIC
    mark = commands.recordings(root)[0].fingerprint[:16]
    stars, before = {"stars": {mark: [WHEN, 1]}}, commands.by_person(root)
    assert tell(browser, stars, Origin="")[0] == 403
    assert tell(browser, stars, Origin="http://example.com")[0] == 403
    assert tell(browser, stars, Sec_Fetch_Site="cross-site")[0] == 403
    assert tell(browser, stars, Host="example.com")[0] == 421
    assert tell(browser, stars, Content_Type="text/plain")[0] == 400
    assert tell(browser, b"{")[0] == 400 and tell(browser, [1])[0] == 400
    for vault in ("Nothing", "..", "%2e%2e", f"{AT}/x", ".qaudio"):
        assert tell(browser, stars, vault)[0] in (400, 404), vault
    assert commands.by_person(root) == before


def test_read_only_all_is_shown_and_nothing_changed(reader: Browser, box: Path) -> None:
    root = box / "Audio" / MUSIC
    before = {one: one.stat().st_mtime_ns for one in root.rglob("*") if one.is_file()}
    _, _, body = reader.ask("GET", "/box/Audio/index.html")
    assert b'<meta name="qaudio-served" content="read-only" data-around>' in body
    song = commands.recordings(root)[0]
    assert reader.ask("GET", f"/box/Audio/{AT}/{quote(song.path)}")[0] == 200
    assert tell(reader, {"stars": {song.fingerprint[:16]: [WHEN, 1]}})[0] == 403
    assert {one: one.stat().st_mtime_ns for one in root.rglob("*") if one.is_file()} == before


def test_a_large_playlist_is_taken_and_no_more(browser: Browser) -> None:
    assert (
        tell(browser, b"[" + b" " * (web.MAX_REQUEST + 10) + b"]")[0] == 400
    )  # (read, and no sense in it)
    status, _, _ = browser.ask(
        "POST",
        f"/box/Audio/{AT}/.qaudio/changes",
        b"",
        {"Content-Length": str(player.LARGEST + 1), "Origin": "x"},
    )
    assert status == 400
