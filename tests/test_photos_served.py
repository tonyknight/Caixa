"""The gallery at Caixa's own address (Phase1-QfotoIntegration, D18, D19, R10, R11)."""

from __future__ import annotations

import http.client
import json
import re
from pathlib import Path
from typing import Any, Iterator

import pytest
from photo_family import Family

from caixa import photos, web
from caixa.service import Service

PAGE = "/box/Photos/index.html"
CHANGES = "/box/Photos/.qfoto/changes"


class Browser:
    def __init__(self, port: int) -> None:
        self.port = port

    def ask(
        self, method: str, path: str, body: bytes | None = None, headers: dict[str, str] | None = None
    ) -> tuple[int, dict[str, str], bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        sent = {"Host": f"127.0.0.1:{self.port}", **(headers or {})}
        connection.request(method, path, body=body, headers=sent)
        reply = connection.getresponse()
        data = reply.read()
        connection.close()
        return reply.status, {name.lower(): value for name, value in reply.getheaders()}, data


@pytest.fixture(scope="module")
def box(tmp_path_factory: pytest.TempPathFactory, photo_family: Family) -> Path:
    from qfoto import commands

    home = tmp_path_factory.mktemp("served")
    service = Service(roots=[home])
    service.box_create(str(home / "Box"), name="Our box", owner="Maria Costa")
    service.close()
    commands.take_in(home / "Box" / "Photos", photo_family.folder, time_zone="UTC")
    return home / "Box"


def serve(box: Path, read_only: bool) -> Iterator[Browser]:
    service = Service(roots=[box.parent], read_only=read_only)
    service.box_open(str(box))
    server = web.CaixaServer(service, 0, inbox_poll=0.5)
    server.start()
    yield Browser(server.port)
    server.stop()
    service.close()


@pytest.fixture
def browser(box: Path) -> Iterator[Browser]:
    yield from serve(box, read_only=False)


@pytest.fixture
def reader(box: Path) -> Iterator[Browser]:
    yield from serve(box, read_only=True)


def policy(headers: dict[str, str]) -> dict[str, str]:
    said = headers["content-security-policy"]
    return dict(f"{part.strip()} ".split(" ", 1) for part in said.split(";"))


def ask(browser: Browser, asked: Any, **headers: str) -> tuple[int, dict[str, Any]]:
    sent = {
        "Content-Type": "application/json",
        "Origin": f"http://127.0.0.1:{browser.port}",
        **{name.replace("_", "-"): value for name, value in headers.items()},
    }
    sent = {name: value for name, value in sent.items() if value}
    status, _, body = browser.ask("POST", CHANGES, json.dumps(asked).encode(), sent)
    try:
        return status, json.loads(body)
    except ValueError:
        return status, {"text": body.decode()}


def test_the_gallery_s_page_lets_in_its_own_scripts_and_no_others(browser: Browser) -> None:
    status, headers, body = browser.ask("GET", PAGE)
    here = f"http://127.0.0.1:{browser.port}/box/Photos/.qfoto"
    assert status == 200 and headers["content-type"].startswith("text/html")
    assert policy(headers)["script-src"].split() == [f"{here}/gallery/", f"{here}/map-cache/"]
    assert "unsafe" not in headers["content-security-policy"] and "sha256" not in headers["content-security-policy"]
    assert f'content="{CHANGES}"'.encode() in body and b"qfoto-served" not in body
    scripts = re.findall(rb'src="([^"]+\.js[^"]*)"', body)
    assert scripts
    for script in scripts:
        status, headers, _ = browser.ask("GET", "/box/Photos/" + script.decode())
        assert status == 200 and headers["content-type"].startswith("text/javascript")
        assert headers["x-content-type-options"] == "nosniff"


def test_no_other_page_is_let_in_more(browser: Browser, box: Path) -> None:
    (box / "index.html").write_text("<html><head></head><body>The box</body></html>")
    (box / "Photos" / "mine.html").write_text("<html><head></head><body>A page of mine</body></html>")
    for path in ("/box/index.html", "/box/Photos/mine.html"):
        status, headers, body = browser.ask("GET", path)
        assert status == 200 and headers["content-security-policy"] == web.box_csp()
        assert b"qfoto-changes" not in body
    assert ".qfoto" not in web.box_csp() and ".qfoto" not in web.APP_CSP


def test_a_page_of_the_person_s_own_is_not_the_gallery(browser: Browser, box: Path) -> None:
    ours = (box / "Photos" / "index.html").read_bytes()
    try:
        (box / "Photos" / "index.html").write_text("<html><head></head><body>My own page</body></html>")
        assert browser.ask("GET", PAGE)[1]["content-security-policy"] == web.box_csp()
    finally:
        (box / "Photos" / "index.html").write_bytes(ours)


def test_what_is_private_of_the_library_is_not_given(browser: Browser, box: Path) -> None:
    from qfoto.serve import OPEN

    assert set(photos.OPEN) == set(OPEN)
    thumbnail = next((box / "Photos/.qfoto/thumbs").rglob("*.jpg")).relative_to(box).as_posix()
    assert browser.ask("GET", "/box/" + thumbnail.replace(" ", "%20"))[0] == 200
    for path in ("data/qfoto.db", "library.yaml", "logs", "Data/qfoto.db", "gallery/../data/qfoto.db"):
        assert browser.ask("GET", f"/box/Photos/.qfoto/{path}")[0] in (403, 404), path
    assert browser.ask("GET", "/box/Photos/.QFOTO/data/qfoto.db")[0] in (403, 404)


def test_albums_are_changed_from_the_gallery(browser: Browser, box: Path) -> None:
    from qfoto import commands

    status, said = ask(browser, {"do": "make", "kind": "smart", "name": "2019", "query": "date:2019"})
    assert status == 200 and commands.about(box / "Photos").smart_albums == 1
    assert ask(browser, {"do": "make", "kind": "smart", "name": "2019", "query": "x"})[0] == 409
    assert ask(browser, {"do": "burn"})[0] == 400
    assert ask(browser, {"do": "remove", "one": said["made"]})[0] == 200
    assert commands.about(box / "Photos").smart_albums == 0


def test_only_the_gallery_itself_asks(browser: Browser, box: Path) -> None:
    from qfoto import commands

    make = {"do": "make", "kind": "album", "name": "Not mine"}
    for headers in (
        {"Origin": "http://elsewhere.example"},
        {"Origin": ""},
        {"Sec_Fetch_Site": "cross-site"},
        {"Host": "elsewhere.example"},
        {"Content_Type": "text/plain"},
    ):
        assert ask(browser, make, **headers)[0] in (400, 403, 421), headers
    assert commands.about(box / "Photos").albums == 0


def test_read_only_shows_everything_and_changes_nothing(reader: Browser, box: Path) -> None:
    from qfoto import commands

    status, _, body = reader.ask("GET", PAGE)
    assert status == 200 and b"qfoto-changes" not in body
    status, said = ask(reader, {"do": "make", "kind": "album", "name": "No"})
    assert status == 403 and commands.about(box / "Photos").albums == 0


def test_a_box_without_photos_has_no_gallery(tmp_path: Path) -> None:
    service = Service(roots=[tmp_path])
    service.box_create(str(tmp_path / "Box"), name="Empty", owner="Maria Costa")
    service.close()
    for browser in serve(tmp_path / "Box", read_only=False):
        assert browser.ask("GET", PAGE)[0] == 404
        assert ask(browser, {"do": "make", "kind": "album", "name": "No"})[0] == 404
    assert not (tmp_path / "Box/Photos").exists()


def test_photos_are_sent_whole_and_videos_in_parts(browser: Browser, box: Path) -> None:
    photo = next((box / "Photos/2023").rglob("*.jpg"))
    path = "/box/" + photo.relative_to(box).as_posix().replace(" ", "%20")
    status, headers, body = browser.ask("GET", path)
    assert status == 200 and body == photo.read_bytes() and headers["content-type"] == "image/jpeg"
    status, headers, body = browser.ask("GET", path, headers={"Range": "bytes=2-5"})
    assert status == 206 and body == photo.read_bytes()[2:6]


