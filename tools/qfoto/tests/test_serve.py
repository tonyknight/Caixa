"""`qfoto serve`: what it answers, to whom, and what it never gives away."""

from __future__ import annotations

import http.client
import json
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

import pytest
from photo_family import Family

from qfoto import cli, index, intake, serve
from qfoto.errors import QfotoError
from qfoto.kinds import content_of
from qfoto.library import Library


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory, family: Family) -> Path:
    root = tmp_path_factory.mktemp("serve") / "Our photos #1"
    with Library.create(root, time_zone="Europe/Lisbon") as library:
        intake.take_in(library, family.folder)
    return root


@pytest.fixture
def root(whole: Path, tmp_path: Path) -> Path:
    return shutil.copytree(whole, tmp_path / whole.name, copy_function=shutil.copy2)


class Client:
    """A program that says exactly what a test tells it to, as no browser would."""

    def __init__(self, server: serve.Server) -> None:
        self.server = server
        self.port = server.server_address[1]
        self.host = f"127.0.0.1:{self.port}"

    def ask(
        self, path: str, method: str = "GET", body: bytes | None = None, **headers: str
    ) -> tuple[int, dict[str, str], bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for name, value in ({"Host": self.host} | headers).items():
            connection.putheader(name.replace("_", "-"), value)
        if body is not None and "Content_Length" not in headers:
            connection.putheader("Content-Length", str(len(body)))
        connection.endheaders(body)
        answer = connection.getresponse()
        said = {name.lower(): value for name, value in answer.getheaders()}
        data = answer.read()
        connection.close()
        return answer.status, said, data

    def status(self, path: str, **about: Any) -> int:
        return self.ask(path, **about)[0]


@contextmanager
def serving(root: Path, **options: Any) -> Iterator[Client]:
    server = serve.Server(root, port=0, **options)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield Client(server)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.fixture
def client(root: Path) -> Iterator[Client]:
    with serving(root) as one:
        yield one


def paths(root: Path, kind: str = "photo") -> list[str]:
    with Library.open(root, read_only=True) as library:
        ask = "SELECT file_path FROM cx_photo WHERE media_kind = ? ORDER BY photo_id"
        return [path for (path,) in library.database.execute(ask, (kind,))]


# --- what it serves ---


def test_the_gallery_its_files_and_the_photos(root: Path, client: Client) -> None:
    status, said, page = client.ask("/")
    assert (status, said["content-type"]) == (200, "text/html; charset=utf-8")
    assert client.ask("/index.html")[2] == page
    for script in re.findall(r'src="([^"]+)"', page.decode()):
        status, said, data = client.ask(f"/{script}?abc")
        assert (status, said["content-type"]) == (200, "text/javascript; charset=utf-8"), script
        assert data == (root / script).read_bytes()
    assert client.ask("/.qfoto/gallery/app/gallery.css")[1]["content-type"].startswith("text/css")
    everything = paths(root) + paths(root, "video")
    assert len(everything) > 40
    for path in everything:
        status, said, data = client.ask("/" + quote(path))
        assert (status, data) == (200, (root / path).read_bytes()), path
        content = content_of(root / path)  # (one is named .JPG and is a PNG)
        assert content and said["content-type"] == serve.MEDIA[content], path
    thumbnail = next((root / ".qfoto/thumbs/small").rglob("*.jpg")).relative_to(root)
    face = next((root / ".qfoto/faces").rglob("*.jpg")).relative_to(root)
    for picture in (thumbnail, face):
        assert client.ask("/" + quote(str(picture)))[1]["content-type"] == "image/jpeg"


def test_only_scripts_of_the_gallery_may_run(client: Client) -> None:
    for host in (client.host, f"localhost:{client.port}"):
        said = client.ask("/", Host=host)[1]
        policy = dict(
            part.strip().split(" ", 1) for part in said["content-security-policy"].split(";")
        )
        assert policy["default-src"] == "'none'"
        own = f"http://{host}/.qfoto"
        assert policy["script-src"] == f"{own}/gallery/ {own}/map-cache/"
        assert policy["frame-ancestors"] == policy["base-uri"] == policy["form-action"] == "'none'"
        assert "unsafe" not in said["content-security-policy"]
    for path in ("/", "/.qfoto/gallery/app/core.js", "/nothing.jpg"):
        said = client.ask(path)[1]
        assert said["x-content-type-options"] == "nosniff"
        assert said["cross-origin-resource-policy"] == "same-origin"


def test_a_page_of_someone_elses_stays_theirs(root: Path) -> None:
    (root / "index.html").write_text("<h1>Mine</h1><script>alert(1)</script>")
    with serving(root) as client:
        status, _, page = client.ask("/")
        assert status == 200
        assert b'content="qfoto"' in page and b"Mine" not in page
        assert client.ask("/index.html")[2] == page


# --- who may ask ---


def test_it_listens_on_this_computer_only(client: Client) -> None:
    assert client.server.server_address[0] == "127.0.0.1"
    assert client.server.address == f"http://127.0.0.1:{client.port}/"
    try:
        others = {info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None)}
    except OSError:
        others = set()
    for address in others - {"127.0.0.1", "::1"}:
        if str(address).startswith("127."):
            continue
        with pytest.raises(OSError):
            socket.create_connection((str(address), client.port), timeout=2).close()


@pytest.mark.parametrize("host", ["photos.example.com", "127.0.0.1", "127.0.0.1:1", "", "evil@"])
def test_another_name_is_refused(client: Client, host: str) -> None:
    """A site can point its own name at this computer, and its page would then be let in."""
    for name in (host, f"{host}:{client.port}" if "example" in host else host):
        for path in ("/", "/.qfoto/gallery/data/manifest.js"):
            assert client.status(path, Host=name) == 403


def test_one_host_and_no_other_address(root: Path, client: Client) -> None:
    def raw(request: str) -> int:
        with socket.create_connection(("127.0.0.1", client.port), timeout=10) as connection:
            connection.sendall(request.encode("latin-1"))
            return int(connection.makefile("rb").readline().split()[1])

    ours = f"Host: {client.host}\r\n"
    end = "Connection: close\r\n\r\n"
    assert raw(f"GET / HTTP/1.1\r\n{ours}{end}") == 200
    assert raw(f"GET / HTTP/1.1\r\n{end}") == 403
    assert raw(f"GET / HTTP/1.1\r\n{ours}Host: example.com\r\n{end}") == 403
    assert raw(f"GET http://example.com/ HTTP/1.1\r\n{ours}{end}") in (400, 404)
    assert raw(f"GET / HTTP/1.0\r\n{end}") == 403


def test_another_sites_page_gets_nothing(root: Path, client: Client) -> None:
    photo = "/" + quote(paths(root)[0])
    for site in ("cross-site", "same-site"):  # (another port of this computer is the same site)
        for path in (photo, "/.qfoto/gallery/data/manifest.js", "/"):
            refused = dict(Sec_Fetch_Site=site, Sec_Fetch_Mode="no-cors", Sec_Fetch_Dest="image")
            assert client.status(path, **refused) == 403
        framed = dict(Sec_Fetch_Site=site, Sec_Fetch_Mode="navigate", Sec_Fetch_Dest="iframe")
        assert client.status("/", **framed) == 403
        followed = dict(Sec_Fetch_Site=site, Sec_Fetch_Mode="navigate", Sec_Fetch_Dest="document")
        assert client.status("/", **followed) == 200, "a link to the gallery works"
        assert client.status(photo, **followed) == 403
    for site in ("same-origin", "none"):
        assert client.status(photo, Sec_Fetch_Site=site) == 200


# --- what it never serves ---


def test_nothing_outside_and_nothing_private(root: Path, client: Client) -> None:
    (root.parent / "secret.jpg").write_bytes((root / paths(root)[0]).read_bytes())
    (root / "notes.txt").write_text("private")
    (root / "page.html").write_text("<script>alert(1)</script>")
    (root / "run.js").write_text("alert(1)")
    (root / ".hidden").mkdir()
    shutil.copy2(root.parent / "secret.jpg", root / ".hidden/one.jpg")
    shutil.copy2(root / ".qfoto/data/qfoto.db", root / "copy.jpg")
    for path in [
        "/../secret.jpg",
        "/2023/../../secret.jpg",
        "/%2e%2e/secret.jpg",
        "/..%2fsecret.jpg",
        "/%2e%2e%2fsecret.jpg",
        "/2023/..%5c..%5csecret.jpg",
        "/" + quote(str(root.parent / "secret.jpg")),
        "//" + quote(str(root.parent / "secret.jpg")),
        "/" + quote(str(root.parent / "secret.jpg"), safe=""),
        "/.qfoto/gallery/../../../secret.jpg",
        "/.qfoto/data/qfoto.db",
        "/.QFOTO/data/qfoto.db",
        "/./.qfoto/data/qfoto.db",
        "//.qfoto/data/qfoto.db",
        "/.qfoto//data/qfoto.db",
        "/.qfoto/gallery/../data/qfoto.db",
        "/.qfoto/gallery/%2e%2e/data/qfoto.db",
        "/%2eqfoto/data/qfoto.db",
        "/.qfoto/library.yaml",
        "/.qfoto/albums.yaml",
        "/.qfoto/lock",
        "/.qfoto/logs/",
        "/.qfoto/gallery/",
        "/.qfoto",
        "/2023",
        "/2023/",
        "/notes.txt",
        "/page.html",
        "/run.js",
        "/copy.jpg",
        "/.hidden/one.jpg",
        "/%00",
        "/%ff%fe.jpg",
        "/" + "a" * 5000,
        *(f"/.qfoto/logs/{quote(log.name)}" for log in (root / ".qfoto/logs").iterdir()),
    ]:
        assert client.status(path) == 404, path


@pytest.mark.skipif(sys.platform == "win32", reason="links need rights on Windows")
def test_a_link_leads_nowhere_else(root: Path, client: Client) -> None:
    photo = (root / paths(root)[0]).read_bytes()
    (root.parent / "secret.jpg").write_bytes(photo)
    (root / "out.jpg").symlink_to(root.parent / "secret.jpg")
    (root / "outside").symlink_to(root.parent)
    (root / ".qfoto/data/photo.jpg").write_bytes(photo)
    (root / "in.jpg").symlink_to(root / ".qfoto/data/photo.jpg")
    (root / ".qfoto/thumbs/data").symlink_to(root / ".qfoto/data")
    (root / "round.jpg").symlink_to(root / "round.jpg")
    (root / "again.jpg").symlink_to(root / paths(root)[0])
    for path in ("out.jpg", "outside/secret.jpg", "in.jpg", ".qfoto/thumbs/data/photo.jpg"):
        assert client.status(f"/{path}") == 404, path
    assert client.status("/round.jpg") == 404
    assert client.status("/again.jpg") == 200


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="only where there are pipes")
def test_a_pipe_does_not_hold_it_up(root: Path, client: Client) -> None:
    os.mkfifo(root / "pipe.jpg")
    assert client.status("/pipe.jpg") == 404


# --- parts of a file, and files the browser has ---


def test_a_video_can_be_moved_through(root: Path, client: Client) -> None:
    path = paths(root, "video")[0]
    data = (root / path).read_bytes()
    at = "/" + quote(path)
    size = len(data)
    assert client.ask(at)[1]["accept-ranges"] == "bytes"
    for asked, first, last in [
        ("bytes=0-99", 0, 99),
        ("bytes=100-", 100, size - 1),
        ("bytes=-50", size - 50, size - 1),
        (f"bytes=5-{size * 2}", 5, size - 1),
        (f"bytes=-{size * 2}", 0, size - 1),
    ]:
        status, said, part = client.ask(at, Range=asked)
        assert (status, part) == (206, data[first : last + 1]), asked
        assert said["content-range"] == f"bytes {first}-{last}/{size}"
        assert said["content-length"] == str(last + 1 - first)
    for beyond in (f"bytes={size}-", "bytes=-0"):
        status, said, _ = client.ask(at, Range=beyond)
        assert (status, said["content-range"]) == (416, f"bytes */{size}")
    for other in ("bytes=9-3", "bytes=0-1,5-6", "lines=1-2", "bytes=a-b"):  # as if not asked
        assert client.ask(at, Range=other)[0::2] == (200, data)
    mark = client.ask(at)[1]["etag"]
    assert client.status(at, Range="bytes=0-9", If_Range=mark) == 206
    assert client.status(at, Range="bytes=0-9", If_Range='"another"') == 200


def test_what_the_browser_has_is_not_sent_again(root: Path, client: Client) -> None:
    path = root / paths(root)[0]
    at = "/" + quote(paths(root)[0])
    for one in (at, "/"):
        _, said, data = client.ask(one)
        assert said["cache-control"] == "no-cache"
        status, again, nothing = client.ask(one, If_None_Match=said["etag"])
        assert (status, nothing, again["etag"]) == (304, b"", said["etag"])
        status, head, nothing = client.ask(one, method="HEAD")
        assert (status, nothing, head["content-length"]) == (200, b"", str(len(data)))
    mark = client.ask(at)[1]["etag"]
    os.utime(path, ns=(1, 1))
    assert client.status(at, If_None_Match=mark) == 200


def test_many_requests_on_one_connection(root: Path, client: Client) -> None:
    connection = http.client.HTTPConnection("127.0.0.1", client.port, timeout=10)
    for path in ("/", "/nothing.jpg", "/.qfoto/gallery/app/core.js", "/" + quote(paths(root)[0])):
        connection.request("GET", path)
        answer = connection.getresponse()
        assert answer.read() and not answer.will_close
    connection.close()


def test_other_ways_of_asking(client: Client) -> None:
    for method in ("PUT", "DELETE", "OPTIONS", "PATCH", "TRACE"):
        assert client.status("/", method=method) in (405, 501)
    assert client.status("/", method="POST", body=b"{}") in (403, 404, 501)


# --- beginning ---


def test_a_gallery_of_another_version_is_made_anew(root: Path) -> None:
    data = root / ".qfoto/gallery/data"
    manifest = (data / "manifest.js").read_text("utf-8")
    old = manifest.replace(f'"version":{index.VERSION}', '"version":1')
    assert old != manifest
    (data / "manifest.js").write_text(old, "utf-8")
    full = next((data / "full").glob("*.js"))
    before = full.read_bytes()
    full.write_bytes(b"old")
    with serving(root, read_only=True) as client:
        assert client.ask("/.qfoto/gallery/data/manifest.js")[2] == old.encode()  # as it is
    with serving(root) as client:
        assert client.ask("/.qfoto/gallery/data/manifest.js")[2] == manifest.encode()
        assert full.read_bytes() == before


def test_it_begins_while_an_import_runs(root: Path) -> None:
    with Library.open(root), serving(root) as client:
        assert client.status("/") == 200


def test_what_cannot_be_served(tmp_path: Path, root: Path) -> None:
    with pytest.raises(QfotoError, match="no qfoto library"):
        serve.Server(tmp_path, port=0)
    for port in (-1, 80, 70000):
        with pytest.raises(QfotoError, match="1024"):
            serve.Server(root, port=port)
    with serving(root) as client:
        with pytest.raises(QfotoError, match="in use"):
            serve.Server(root, port=client.port)
        other = serve.Server(root)  # with none asked for, it finds one
        other.server_close()
    (root / "index.html").unlink()
    with pytest.raises(QfotoError, match="qfoto scan"):
        serve.Server(root, port=0, read_only=True)


@pytest.mark.skipif(sys.platform == "win32", reason="Ctrl-C is sent another way on Windows")
def test_the_command(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    command = [sys.executable, "-u", "-m", "qfoto", "serve", str(root), "--port", "0"]
    ran = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert ran.stdout is not None
    first = ran.stdout.readline()
    address = re.search(r"http://127\.0\.0\.1:(\d+)/", first)
    assert address, first
    connection = http.client.HTTPConnection("127.0.0.1", int(address[1]), timeout=10)
    connection.request("GET", "/")
    assert connection.getresponse().status == 200
    connection.close()
    ran.send_signal(signal.SIGINT)
    out, error = ran.communicate(timeout=10)
    assert (ran.returncode, error) == (0, "")
    assert "Stopped" in out
    assert cli.main(["serve", str(root / "2023")]) == 2
    assert "no qfoto library" in capsys.readouterr().err


# --- changing albums ---


def change(client: Client, asked: Any, **headers: str) -> tuple[int, Any]:
    body = asked if isinstance(asked, bytes) else json.dumps(asked).encode()
    said = {
        "Origin": f"http://{client.host}",
        "Content_Type": "application/json",
        "Sec_Fetch_Site": "same-origin",
    } | headers
    said = {name: value for name, value in said.items() if value}
    status, about, answer = client.ask(serve.CHANGES, method="POST", body=body, **said)
    if about["content-type"].startswith("application/json"):
        return status, json.loads(answer)
    return status, answer.decode()


def albums_js(root: Path) -> Any:
    text = (root / ".qfoto/gallery/data/albums.js").read_text("utf-8")
    return json.loads(text[len("qfoto.albums(") : -len(");\n")])


def test_the_page_knows_whether_albums_can_be_changed(root: Path, client: Client) -> None:
    mark = b'<meta name="qfoto-changes"'
    assert mark in client.ask("/")[2]
    assert mark not in (root / "index.html").read_bytes()
    with serving(root, read_only=True) as other:
        assert mark not in other.ask("/")[2]


def test_making_changing_and_removing(root: Path, client: Client) -> None:
    with Library.open(root) as library:
        ids = [id for (id,) in library.database.execute("SELECT photo_id FROM cx_photo LIMIT 5")]
    status, said = change(
        client, {"do": "make", "kind": "smart", "name": "Ana", "query": 'person:"Ana Silva"'}
    )
    assert status == 200
    assert said["made"][0] == "smart"
    assert said["albums"] == albums_js(root)
    assert said["mark"] in client.ask("/.qfoto/gallery/data/manifest.js")[2].decode()
    ana = said["made"]
    trips = change(client, {"do": "make", "kind": "folder", "name": "Trips"})[1]["made"]
    asked = {"do": "make", "kind": "album", "name": "Lisbon", "photos": ids, "folder": trips[1]}
    status, said = change(client, asked | {"about": "In July"})
    lisbon = said["made"]
    assert [one["name"] for one in said["albums"]] == ["Ana", "Trips"]
    assert said["albums"][1]["holds"][0] | {"id": 0} == {
        "kind": "album", "id": 0, "name": "Lisbon", "about": "In July", "photos": ids,
    }  # fmt: skip

    everything = {"do": "change", "one": ana, "name": "Ana and Rosa", "about": "Sisters"}
    everything |= {"query": "person:Rosa", "folder": trips[1], "place": 0}
    status, said = change(client, everything)
    assert status == 200
    (folder,) = said["albums"]
    assert [one["name"] for one in folder["holds"]] == ["Ana and Rosa", "Lisbon"]
    assert (folder["holds"][0]["query"], folder["holds"][0]["about"]) == ("person:Rosa", "Sisters")
    status, said = change(client, {"do": "change", "one": ana, "folder": None, "place": 0})
    assert [one["name"] for one in said["albums"]] == ["Ana and Rosa", "Trips"]
    status, said = change(client, {"do": "change", "one": ana, "about": ""})
    assert "about" not in said["albums"][0] and said["albums"][0]["name"] == "Ana and Rosa"

    asked = {"do": "take out", "one": lisbon, "photos": ids[:2]}
    assert change(client, asked)[1]["number"] == 2
    assert change(client, asked)[1]["number"] == 0
    asked = {"do": "put in", "one": lisbon, "photos": ids[:3]}
    said = change(client, asked)[1]
    assert said["number"] == 2
    assert sorted(said["albums"][1]["holds"][0]["photos"]) == ids

    for one in (ana, trips, lisbon):
        status, said = change(client, {"do": "remove", "one": one})
        assert status == 200
    assert (said["albums"], said["mark"]) == ([], None)
    assert all((root / path).is_file() for path in paths(root))


def test_what_cannot_be_done_is_said_and_nothing_is_changed(root: Path, client: Client) -> None:
    smart = {"do": "make", "kind": "smart", "name": "Ana", "query": "ana"}
    one = change(client, smart)[1]["made"]
    before = (root / ".qfoto/albums.yaml").read_bytes()
    folder = {"do": "make", "kind": "folder", "name": "A"}
    for asked, why in [
        (smart, "already a smart album called “Ana”"),
        (smart | {"name": "  "}, "needs a name"),
        (smart | {"name": "B", "query": ""}, "needs a query"),
        (smart | {"name": "B", "folder": 999}, "not there any more"),
        ({"do": "remove", "one": ["album", 999]}, "not there any more"),
        ({"do": "make", "kind": "album", "name": "B", "photos": [999999]}, "not in the library"),
        ({"do": "change", "one": one, "name": "B", "folder": 999, "place": 0}, "not there"),
        (folder | {"kind": "box"}, "no such kind"),
    ]:
        status, said = change(client, asked)
        assert status == 409, asked
        assert why in said["wrong"], asked
    for asked in [
        b"", b"[]", b"{", b'"make"', b"\xff", {}, {"do": "drop"}, {"do": ["make"]},
        {"do": "remove"}, {"do": "remove", "one": "smart 1"}, {"do": "remove", "one": ["smart"]},
        {"do": "remove", "one": ["smart", "1"]}, {"do": "remove", "one": ["smart", True]},
        {"do": "remove", "one": ["cx_photo", 1]}, {"do": "remove", "one": ["smart", 2**80]},
        folder | {"name": 5}, folder | {"name": None}, folder | {"folder": "1"},
        {"do": "put in", "one": ["album", 1]}, {"do": "put in", "one": ["smart", 1], "photos": [1]},
        {"do": "put in", "one": ["album", 1], "photos": [1, "2"]},
        {"do": "change", "one": one, "folder": None}, {"do": "change", "one": one, "place": 1.5},
    ]:  # fmt: skip
        status, said = change(client, asked)
        assert status == 400, asked
        assert said["wrong"], asked
    assert (root / ".qfoto/albums.yaml").read_bytes() == before


def test_only_the_gallery_itself_changes_albums(root: Path, client: Client) -> None:
    asked = {"do": "make", "kind": "folder", "name": "A"}
    for headers in [
        {"Origin": "https://example.com"},
        {"Origin": "null"},
        {"Origin": ""},
        {"Origin": f"http://localhost:{client.port}"},  # (a page of the other name)
        {"Origin": "http://127.0.0.1:1"},
        {"Sec_Fetch_Site": "cross-site"},
        {"Sec_Fetch_Site": "same-site"},
        {"Host": "example.com", "Origin": "http://example.com"},
    ]:
        assert change(client, asked, **headers)[0] == 403, headers
    for kind in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data", ""):
        assert change(client, asked, Content_Type=kind)[0] == 415
    assert change(client, asked, Content_Length=str(10**9))[0] == 413
    assert change(client, asked, Content_Length="-1")[0] == 411
    assert client.status("/", method="POST", body=b"{}") == 404
    assert client.status(serve.CHANGES) == 404
    with serving(root, read_only=True) as other:
        assert change(other, asked)[0] == 403
    assert not (root / ".qfoto/albums.yaml").exists()
    other_name = f"localhost:{client.port}"
    assert change(client, asked, Host=other_name, Origin=f"http://{other_name}")[0] == 200


def test_changes_wait_for_each_other_and_not_for_an_import(root: Path, client: Client) -> None:
    done: list[int] = []

    def make(number: int) -> None:
        done.append(change(client, {"do": "make", "kind": "folder", "name": str(number)})[0])

    threads = [threading.Thread(target=make, args=(number,)) for number in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert done == [200] * 8
    assert len(albums_js(root)) == 8
    with Library.open(root):  # an import, say
        status, said = change(client, {"do": "make", "kind": "folder", "name": "Later"})
        assert status == 409 and "Try again when it is done" in said["wrong"]
        assert client.status("/") == 200
    assert change(client, {"do": "make", "kind": "folder", "name": "Later"})[0] == 200
