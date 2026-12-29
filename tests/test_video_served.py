"""qvideo's page at Caixa's own address (Istanbul/QVideo, D38)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

import pytest
from qvideo import commands
from served_box import Browser, serve

from caixa import video, web
from caixa.service import Service
from caixa.vaults import player

HOME = "Our films #1; 100%"  # (a name with everything that means something in an address, or in a policy)
AT = quote(HOME, safe="")
WHEN = "2026-12-20T10:00:00.000Z"


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory, video_vaults: Path) -> Path:
    home = tmp_path_factory.mktemp("served")
    service = Service(roots=[home])
    service.box_create(str(home / "Box"), name="Our box", owner="Maria Costa")
    service.close()
    commands.copy_vault(video_vaults / "Home Videos", home / "Box" / "Video" / HOME)
    commands.copy_vault(video_vaults / "Music Videos", home / "Box" / "Video" / "Music Videos")
    commands.page_above(home / "Box" / "Video")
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
    status, _, said = browser.ask("POST", f"/box/Video/{vault}/.qvideo/changes", body, sent)
    try:
        return status, json.loads(said)
    except ValueError:
        return status, {"text": said.decode()}


def test_the_page_lets_in_its_own_scripts_and_no_others(browser: Browser) -> None:
    here = f"http://127.0.0.1:{browser.port}/box/Video/"
    data = f"{here}{AT}/.qvideo/page/data/"
    for page, scripts in {
        "": [
            f"{here}.qvideo/page/",
            f"{here}.qvideo/library.js",
            f"{here}Music%20Videos/.qvideo/page/data/",
            data,
        ],
        f"{AT}/": [f"{here}{AT}/.qvideo/page/"],
    }.items():
        status, headers, body = browser.ask("GET", f"/box/Video/{page}index.html")
        assert status == 200 and headers["content-type"].startswith("text/html")
        assert sorted(policy(headers)["script-src"].split()) == sorted(scripts)
        assert (
            "unsafe" not in headers["content-security-policy"]
            and "sha256" not in headers["content-security-policy"]
        )
        assert b'<meta name="qvideo-served" content="changes" data-around>' in body
        found = re.findall(rb'src="([^"]+\.js[^"]*)"', body)
        assert found
        for script in found:
            status, headers, _ = browser.ask("GET", f"/box/Video/{page}{script.decode()}")
            assert status == 200 and headers["content-type"].startswith("text/javascript")
            assert headers["x-content-type-options"] == "nosniff"


def test_no_other_page_is_let_in_more(browser: Browser, box: Path) -> None:
    (box / "index.html").write_text("<html><head></head><body>The box</body></html>")
    (box / "Video" / HOME / "mine.html").write_text(
        "<html><head></head><body>A page of mine</body></html>"
    )
    (box / "Video" / "Letters").mkdir()
    (box / "Video" / "Letters" / "index.html").write_text(
        "<html><head></head><body>No vault</body></html>"
    )
    for path in ("index.html", f"Video/{AT}/mine.html", "Video/Letters/index.html"):
        status, headers, body = browser.ask("GET", f"/box/{path}")
        assert status == 200 and headers["content-security-policy"] == web.box_csp()
        assert b"qvideo-served" not in body
    assert ".qvideo" not in web.box_csp() and ".qvideo" not in web.APP_CSP


def test_every_video_can_be_moved_through_and_has_its_still(browser: Browser, box: Path) -> None:
    videos = commands.videos(box / "Video" / HOME)
    kinds = set()
    for one in videos:
        status, headers, body = browser.ask(
            "GET", f"/box/Video/{AT}/{quote(one.path)}", headers={"Range": "bytes=10-19"}
        )
        file = (box / "Video" / HOME / one.path).read_bytes()
        assert status == 206 and body == file[10:20]
        assert headers["content-range"] == f"bytes 10-19/{len(file)}"
        plays = one.browser != "no"  # (what no browser plays is offered to be kept)
        assert ("content-disposition" in headers) is not plays, one.path
        if plays:
            kinds.add(headers["content-type"])
        assert browser.ask("GET", f"/box/Video/{AT}/{one.still}")[1]["content-type"] == "image/jpeg"
    assert kinds == {"video/mp4", "video/quicktime", "video/webm"}  # (the same on every computer)


def test_what_is_private_of_a_vault_is_not_given(browser: Browser) -> None:
    assert set(video.OPEN) == set(commands.OPEN) and player.LARGEST == commands.LARGEST_CHANGE
    for path in (
        "data/qvideo.db",
        "Data/qvideo.db",
        "vault.yaml",
        "names.yaml",
        "logs",
        "imports.jsonl",
        "page/../data/qvideo.db",
    ):
        assert browser.ask("GET", f"/box/Video/{AT}/.qvideo/{path}")[0] in (403, 404), path
    assert browser.ask("GET", f"/box/Video/{AT}/.QVIDEO/data/qvideo.db")[0] in (403, 404)


def test_what_a_person_does_is_kept_in_the_vault(browser: Browser, box: Path) -> None:
    root = box / "Video" / HOME
    video = next(one for one in commands.videos(root) if one.stars is None)
    mark = video.fingerprint[:16]
    status, said = tell(browser, {"stars": {mark: [WHEN, 4]}, "plays": [[mark, WHEN]]})
    assert status == 200 and said["refused"] == []
    now = next(one for one in commands.videos(root) if one.fingerprint == video.fingerprint)
    assert (now.stars, now.plays) == (4, video.plays + 1)
    # one that is put there by hand is on the page the next time it is asked for
    lists = root / "Playlists"
    lists.mkdir(exist_ok=True)
    (lists / "By hand.json").write_text(
        json.dumps({"playlist": {"title": "By hand", "track": [{"identifier": f"qvideo:{mark}"}]}}),
        encoding="utf-8",
    )
    before = commands.about(root).playlists
    browser.ask("GET", "/box/Video/index.html")
    assert commands.about(root).playlists == before + 1


def test_only_the_page_changes_anything(browser: Browser, box: Path) -> None:
    root = box / "Video" / HOME
    mark = commands.videos(root)[0].fingerprint[:16]
    stars, before = {"stars": {mark: [WHEN, 1]}}, commands.by_person(root)
    assert tell(browser, stars, Origin="")[0] == 403
    assert tell(browser, stars, Origin="http://example.com")[0] == 403
    assert tell(browser, stars, Sec_Fetch_Site="cross-site")[0] == 403
    assert tell(browser, stars, Host="example.com")[0] == 421
    assert tell(browser, stars, Content_Type="text/plain")[0] == 400
    assert tell(browser, b"{")[0] == 400 and tell(browser, [1])[0] == 400
    for vault in ("Nothing", "..", "%2e%2e", f"{AT}/x", ".qvideo"):
        assert tell(browser, stars, vault)[0] in (400, 404), vault
    assert commands.by_person(root) == before


def test_read_only_all_is_shown_and_nothing_changed(
    reader: Browser, box: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = box / "Video" / HOME
    before = {one: one.stat().st_mtime_ns for one in root.rglob("*") if one.is_file()}
    _, _, body = reader.ask("GET", "/box/Video/index.html")
    assert b'<meta name="qvideo-served" content="read-only" data-around>' in body
    video = commands.videos(root)[0]
    assert reader.ask("GET", f"/box/Video/{AT}/{quote(video.path)}")[0] == 200
    assert tell(reader, {"stars": {video.fingerprint[:16]: [WHEN, 1]}})[0] == 403
    # opening one in this computer's own player writes nothing: it goes there too
    opened: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "qvideo.opening.play", lambda vault, mark: opened.append((vault.root.name, mark))
    )
    assert tell(reader, {"open": video.fingerprint[:16]}) == (200, {})
    assert opened == [(HOME, video.fingerprint[:16])]
    assert tell(reader, {"open": "../../x"})[0] == 400 and len(opened) == 1
    assert {one: one.stat().st_mtime_ns for one in root.rglob("*") if one.is_file()} == before


def test_a_large_playlist_is_taken_and_no_more(browser: Browser) -> None:
    assert (
        tell(browser, b"[" + b" " * (web.MAX_REQUEST + 10) + b"]")[0] == 400
    )  # (read, and no sense in it)
    status, _, _ = browser.ask(
        "POST",
        f"/box/Video/{AT}/.qvideo/changes",
        b"",
        {"Content-Length": str(player.LARGEST + 1), "Origin": "x"},
    )
    assert status == 400
