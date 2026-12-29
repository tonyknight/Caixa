"""`qvideo serve`: what it answers, to whom, and what it never gives away."""

from __future__ import annotations

import http.client
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
from pathlib import Path
from typing import Iterator
from urllib.parse import quote

import pytest
from made_up_video_client import Client, serving
from video_family import Family, film

from qvideo import cli, importer, index, listening, opening, scan, serve, stills
from qvideo.errors import QvideoError
from qvideo.vault import Vault

VIDEOS = "Our videos #1; 100%"  # (a name with everything that means something in an address, or in a policy)


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory, family: Family) -> Path:
    """A library: videos that were taken in, and a folder that is used where it lies."""
    around = tmp_path_factory.mktemp("serve") / "Video"
    with Vault.create(around / VIDEOS) as vault:
        importer.take_in(vault, family.home)
        stills.keep(vault)
    shutil.copytree(family.home, around / "Kept", copy_function=shutil.copy2)
    with Vault.create(around / "Kept", in_place=True) as vault:
        scan.scan(vault)
        stills.keep(vault)
    return around


@pytest.fixture
def around(whole: Path, tmp_path: Path) -> Path:
    return shutil.copytree(whole, tmp_path / whole.name, copy_function=shutil.copy2)


@pytest.fixture
def root(around: Path) -> Path:
    return around / VIDEOS


@pytest.fixture
def client(root: Path) -> Iterator[Client]:
    with serving(root) as one:
        yield one


def played(root: Path) -> list[str]:
    """Every video's file."""
    with Vault.open(root, read_only=True) as vault:
        ask = "SELECT file_path FROM cx_video WHERE missing_since IS NULL ORDER BY video_id"
        return [path for (path,) in vault.database.execute(ask)]


# --- what it serves ---


def everything_of(client: Client, root: Path, at: str) -> None:
    status, said, page = client.ask(f"/{at}")
    assert (status, said["content-type"]) == (200, "text/html; charset=utf-8")
    assert client.ask(f"/{at}index.html")[2] == page
    for script in re.findall(r'src="([^"]+)"', page.decode()):
        status, said, data = client.ask(f"/{at}{script}?abc")
        assert (status, said["content-type"]) == (200, "text/javascript; charset=utf-8"), script
        assert data == (root / script).read_bytes()
    assert client.ask(f"/{at}.qvideo/page/app/page.css")[1]["content-type"].startswith("text/css")
    everything = played(root)
    assert len(everything) > 15
    for path in everything:
        status, said, data = client.ask(f"/{at}{quote(path)}")
        assert (status, data) == (200, (root / path).read_bytes()), path
        seen = path.lower().endswith((".mp4", ".m4v", ".mov", ".webm", ".mkv"))  # by some browser
        kind = "video/" if seen else "application/octet-stream"
        assert said["content-type"].startswith(kind), path
    still = next((root / ".qvideo/stills").rglob("*.jpg")).relative_to(root).as_posix()
    assert client.ask(f"/{at}{quote(still)}")[1]["content-type"] == "image/jpeg"


def test_a_vault_its_page_and_its_videos(root: Path, client: Client) -> None:
    everything_of(client, root, "")


def test_a_library_and_each_vault_in_it(around: Path) -> None:
    with serving(around) as client:
        page = client.ask("/")[2]
        assert b"data-library" in page and page == client.ask("/index.html")[2]
        for script in (*re.findall(r'src="([^"]+)"', page.decode()), ".qvideo/library.js"):
            assert client.ask(f"/{script}")[2] == (around / script).read_bytes()
        for name in (VIDEOS, "Kept"):
            everything_of(client, around / name, quote(name, safe="") + "/")
        assert client.status(f"/{quote('Elsewhere')}/") == 404


def test_only_scripts_of_the_player_may_run(around: Path) -> None:
    at = quote(VIDEOS, safe="")
    with serving(around) as client:
        for host in (client.host, f"localhost:{client.port}"):
            here = f"http://{host}/"
            for page, scripts in {
                "": f"{here}.qvideo/page/ {here}.qvideo/library.js {here}Kept/.qvideo/page/data/ {here}{at}/.qvideo/page/data/",
                f"{at}/": f"{here}{at}/.qvideo/page/",
            }.items():
                said = client.ask(f"/{page}", Host=host)[1]
                policy = dict(
                    part.strip().split(" ", 1)
                    for part in said["content-security-policy"].split(";")
                )
                assert policy["default-src"] == "'none'"
                assert policy["script-src"] == scripts
                assert policy["style-src"] == f"{here}{page}.qvideo/page/app/"
                assert policy["frame-ancestors"] == policy["base-uri"] == policy["form-action"] == "'none'"  # fmt: skip
                assert "unsafe" not in said["content-security-policy"]
        for path in ("/", "/.qvideo/page/app/core.js", "/nothing.mp4"):
            said = client.ask(path)[1]
            assert said["x-content-type-options"] == "nosniff"
            assert said["cross-origin-resource-policy"] == "same-origin"


def test_a_page_of_someone_elses_stays_theirs(root: Path) -> None:
    (root / "index.html").write_text("<h1>Mine</h1><script>alert(1)</script>")
    with serving(root) as client:
        status, _, page = client.ask("/")
        assert status == 200
        assert b'content="qvideo"' in page and b"Mine" not in page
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


@pytest.mark.parametrize("host", ["video.example.com", "127.0.0.1", "127.0.0.1:1", "", "evil@"])
def test_another_name_is_refused(client: Client, host: str) -> None:
    """A site can point its own name at this computer, and its page would then be let in."""
    for name in (host, f"{host}:{client.port}" if "example" in host else host):
        for path in ("/", "/.qvideo/page/data/manifest.js"):
            assert client.status(path, Host=name) == 403


def test_one_host_and_no_other_address(client: Client) -> None:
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
    film = "/" + quote(played(root)[0])
    for site in ("cross-site", "same-site"):  # (another port of this computer is the same site)
        for path in (film, "/.qvideo/page/data/manifest.js", "/"):
            refused = dict(Sec_Fetch_Site=site, Sec_Fetch_Mode="no-cors", Sec_Fetch_Dest="video")
            assert client.status(path, **refused) == 403
        framed = dict(Sec_Fetch_Site=site, Sec_Fetch_Mode="navigate", Sec_Fetch_Dest="iframe")
        assert client.status("/", **framed) == 403
        followed = dict(Sec_Fetch_Site=site, Sec_Fetch_Mode="navigate", Sec_Fetch_Dest="document")
        assert client.status("/", **followed) == 200, "a link to the player works"
        assert client.status(film, **followed) == 403
    for site in ("same-origin", "none"):
        assert client.status(film, Sec_Fetch_Site=site) == 200


# --- what it never serves ---


def test_nothing_outside_and_nothing_private(around: Path, root: Path) -> None:
    film = (root / played(root)[0]).read_bytes()
    shutil.copytree(root, around / ".hidden vault")
    (around / "Not a vault").mkdir()
    for path in ("../secret.mp4", "beside.mp4", "Not a vault/one.mp4", f"{VIDEOS}/.hidden/one.mp4"):
        (around / path).parent.mkdir(exist_ok=True)
        (around / path).write_bytes(film)
    (root / "notes.txt").write_text("private")
    (root / "page.html").write_text("<script>alert(1)</script>")
    (root / "run.js").write_text("alert(1)")
    (root / ".qvideo/logs").mkdir(exist_ok=True)
    (root / ".qvideo/logs/log.txt").write_text("private")
    shutil.copy2(root / ".qvideo/data/qvideo.db", root / "copy.mp4")
    database = ".qvideo/data/qvideo.db"
    inside = [
        "../beside.mp4", "..%2fbeside.mp4", "%2e%2e/beside.mp4", "x/../../beside.mp4", "x/..%5c..%5cbeside.mp4",
        quote(str(around / "beside.mp4")), f"/{quote(str(around / 'beside.mp4'))}", quote(str(around / "beside.mp4"), safe=""),
        ".qvideo/page/../../../beside.mp4", database, ".QVIDEO/data/qvideo.db", f"./{database}", f"/{database}", ".qvideo//data/qvideo.db",
        ".qvideo/page/../data/qvideo.db", ".qvideo/page/%2e%2e/data/qvideo.db", "%2eqvideo/data/qvideo.db", ".qvideo/vault.yaml",
        ".qvideo/names.yaml", ".qvideo/purpose.yaml", ".qvideo/README.txt", ".qvideo/lock", ".qvideo/logs/", ".qvideo/logs/log.txt", ".qvideo/page/", ".qvideo",
        "notes.txt", "page.html", "run.js", "copy.mp4", ".hidden/one.mp4", "%00", "%ff%fe.mp4", "a" * 5000,
    ]  # fmt: skip
    with serving(root) as client:
        for path in (*inside, "../secret.mp4", "../../secret.mp4"):
            assert client.status(f"/{path}") == 404, path
    at = quote(VIDEOS, safe="")
    with serving(around) as client:
        for path in (
            *(f"{at}/{one}" for one in inside), at, "beside.mp4", "Not a vault/one.mp4".replace(" ", "%20"), ".hidden%20vault/",
            ".hidden%20vault/.qvideo/page/data/manifest.js", "../secret.mp4", f"{at}/../beside.mp4", f"Kept/../{at}/{quote(played(root)[0])}",
            ".qvideo", ".qvideo/page", ".qvideo/page/../../beside.mp4", ".qvideo/data/qvideo.db", f"{quote(VIDEOS.upper(), safe='')}/",
        ):  # fmt: skip
            assert client.status(f"/{path}") == 404, path


@pytest.mark.skipif(sys.platform == "win32", reason="links need rights on Windows")
def test_a_link_leads_nowhere_else(root: Path, client: Client) -> None:
    film = (root / played(root)[0]).read_bytes()
    (root.parent / "secret.mp4").write_bytes(film)
    (root / "out.mp4").symlink_to(root.parent / "secret.mp4")
    (root / "outside").symlink_to(root.parent)
    (root / ".qvideo/data/film.mp4").write_bytes(film)
    (root / "in.mp4").symlink_to(root / ".qvideo/data/film.mp4")
    (root / ".qvideo/stills").mkdir(exist_ok=True)
    (root / ".qvideo/stills/data").symlink_to(root / ".qvideo/data")
    (root / "round.mp4").symlink_to(root / "round.mp4")
    (root / "again.mp4").symlink_to(root / played(root)[0])
    for path in ("out.mp4", "outside/secret.mp4", "in.mp4", ".qvideo/stills/data/film.mp4"):
        assert client.status(f"/{path}") == 404, path
    assert client.status("/round.mp4") == 404
    assert client.status("/again.mp4") == 200


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="only where there are pipes")
def test_a_pipe_does_not_hold_it_up(root: Path, client: Client) -> None:
    os.mkfifo(root / "pipe.mp4")
    assert client.status("/pipe.mp4") == 404


# --- parts of a file, and files the browser has ---


def test_a_film_of_several_gigabytes_can_be_moved_through(root: Path) -> None:
    """More than 4 GB, of which the disk has only the ends."""
    path, end = root / "2004/long.mp4", b"the end of it"
    path.parent.mkdir(exist_ok=True)
    film(path, "avc", 60, 1)
    size = 5 * (1 << 30) + 7
    with open(path, "r+b") as file:
        head = file.read(64)
        file.seek(size - len(end))
        file.write(end)
    if path.stat().st_blocks * 512 > 1 << 30:
        pytest.skip("this disk has no files with holes")
    with serving(root) as client:
        for asked, wanted in (("bytes=0-63", head), (f"bytes={size - len(end)}-", end), (f"bytes=-{len(end)}", end)):  # fmt: skip
            status, said, part = client.ask("/2004/long.mp4", Range=asked)
            assert (status, part) == (206, wanted) and said["content-range"].endswith(f"/{size}")
        middle = 1 << 32
        status, _, part = client.ask("/2004/long.mp4", Range=f"bytes={middle}-{middle + (1 << 20) - 1}")  # fmt: skip
        assert (status, part) == (206, bytes(1 << 20))
        assert client.ask("/2004/long.mp4", method="HEAD")[1]["content-length"] == str(size)


def test_a_film_can_be_moved_through(root: Path, client: Client) -> None:
    path = played(root)[0]
    data = (root / path).read_bytes()
    at = "/" + quote(path)
    size = len(data)
    assert client.ask(at)[1]["accept-ranges"] == "bytes"
    for asked, first, last in [
        ("bytes=0-99", 0, 99), ("bytes=100-", 100, size - 1), ("bytes=-50", size - 50, size - 1),
        (f"bytes=5-{size * 2}", 5, size - 1), (f"bytes=-{size * 2}", 0, size - 1),
    ]:  # fmt: skip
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
    path = root / played(root)[0]
    at = "/" + quote(played(root)[0])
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
    for path in ("/", "/nothing.mp4", "/.qvideo/page/app/core.js", "/" + quote(played(root)[0])):
        connection.request("GET", path)
        answer = connection.getresponse()
        assert answer.read() and not answer.will_close
    connection.close()


def test_other_ways_of_asking(client: Client) -> None:
    for method in ("PUT", "DELETE", "OPTIONS", "PATCH", "TRACE"):
        assert client.status("/", method=method) in (405, 501)
    assert client.status("/", method="POST", body=b"{}") in (403, 404, 501)


# --- beginning ---


def test_a_page_of_another_version_is_made_anew(root: Path) -> None:
    data = root / ".qvideo/page/data"
    manifest = (data / "manifest.js").read_text("utf-8")
    old = manifest.replace(f'"version":{index.VERSION}', '"version":0')
    assert old != manifest
    (data / "manifest.js").write_text(old, "utf-8")
    piece = next((data / "videos").glob("*.js"))
    before = piece.read_bytes()
    piece.write_bytes(b"old")
    with serving(root, read_only=True) as client:
        assert client.ask("/.qvideo/page/data/manifest.js")[2] == old.encode()  # as it is
        assert b'content="read-only"' in client.ask("/")[2]
    with serving(root) as client:
        assert client.ask("/.qvideo/page/data/manifest.js")[2] == manifest.encode()
        assert piece.read_bytes() == before
        assert b'content="changes"' in client.ask("/")[2]


def test_it_begins_while_an_import_runs(root: Path) -> None:
    with Vault.open(root), serving(root) as client:
        assert client.status("/") == 200


def test_what_cannot_be_served(tmp_path: Path, around: Path, root: Path) -> None:
    (tmp_path / "empty").mkdir()
    with pytest.raises(QvideoError, match="no qvideo vault"):
        serve.Server(tmp_path / "empty", port=0)
    for port in (-1, 80, 70000):
        with pytest.raises(QvideoError, match="1024"):
            serve.Server(root, port=port)
    with serving(root) as client:
        with pytest.raises(QvideoError, match="in use"):
            serve.Server(root, port=client.port)
        other = serve.Server(root)  # with none asked for, it finds one
        other.server_close()
    (root / "index.html").unlink()
    with pytest.raises(QvideoError, match="qvideo scan"):
        serve.Server(root, port=0, read_only=True)


def test_a_broken_vault_does_not_stop_the_others(around: Path, root: Path) -> None:
    (root / ".qvideo/data/qvideo.db").unlink()
    with serving(around) as client:
        assert client.status("/Kept/") == 200
        [trouble] = client.server.troubles
        assert VIDEOS in trouble and "qvideo rebuild" in trouble
    with pytest.raises(QvideoError, match="qvideo rebuild"):
        serve.Server(root, port=0)


def test_a_folder_with_one_vault_in_it(tmp_path: Path, root: Path) -> None:
    (tmp_path / "around").mkdir()
    shutil.move(str(root), tmp_path / "around" / "Videos")
    with serving(tmp_path / "around") as client:
        assert b"data-library" not in client.ask("/")[2]
        assert client.status("/.qvideo/page/data/manifest.js") == 200
    assert sorted(one.name for one in (tmp_path / "around").iterdir()) == ["Videos"]


@pytest.mark.skipif(sys.platform == "win32", reason="Ctrl-C is sent another way on Windows")
def test_the_command(root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    command = [sys.executable, "-u", "-m", "qvideo", "serve", str(root), "--port", "0"]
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
    assert cli.main(["serve", str(tmp_path / "nowhere")]) == 2
    assert "There is no folder" in capsys.readouterr().err


def test_the_player_for_a_server_of_ones_own(around: Path, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    """The same page and policy as here, at any address; and what is done in it is kept."""
    at, address = quote(VIDEOS, safe=""), "http://127.0.0.1:9/of/mine/"
    player = serve.Player()
    above, own = player.page(around, address), player.page(root, f"{address}{at}/")
    with serving(around) as client:
        for path, page in (("/", above), (f"/{at}/", own)):
            _, headers, body = client.ask(path)
            assert page and page.body == body and page.file == "index.html"
            assert page.policy == headers["content-security-policy"].replace(f"http://{client.host}/", address)  # fmt: skip
    assert player.page(around / "nothing", address) is None

    def stars() -> dict[str, float]:
        with Vault.open(root, read_only=True) as vault:
            return {mark[:16]: many for mark, (_, _, many) in listening.counted(vault).items() if many}  # fmt: skip

    with Vault.open(root, read_only=True) as vault:
        mark = min(listening.counted(vault))[:16]
    asked, started = b'{"stars": {"%s": ["2026-12-20T10:00:00.000Z", 3]}}' % mark.encode(), []
    monkeypatch.setattr(opening, "start", lambda path: not started.append(path))  # type: ignore[func-returns-value]
    looking = serve.Player(read_only=True)
    assert looking.change(root, asked)[0] == 403 and stars() == {}
    assert looking.change(root, b'{"open": "%s"}' % mark.encode())[0] == 200 and len(started) == 1
    assert player.change(root, asked)[0] == 200 and stars() == {mark: 3}
    assert player.change(root, b" " * (serve.LARGEST + 1))[0] == 413
    assert player.change(around, asked)[0] == 404
    for one, said in (
        (looking, b'content="read-only">'),
        (serve.Player(around=True), b'content="changes" data-around>'),
    ):
        page = one.page(around, address)
        assert page and b'<meta name="qvideo-served" ' + said in page.body
