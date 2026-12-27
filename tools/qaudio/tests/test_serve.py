"""`qaudio serve`: what it answers, to whom, and what it never gives away."""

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
from audio_family import Family
from made_up_client import Client, serving

from qaudio import cli, commands, importer, index, scan, serve
from qaudio.errors import QaudioError
from qaudio.sound import media
from qaudio.vault import Vault

MUSIC = "Our music #1; 100%"  # (a name with everything that means something in an address, or in a policy)


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory, family: Family) -> Path:
    """A library: music that was taken in, and a folder that is used where it lies."""
    around = tmp_path_factory.mktemp("serve") / "Audio"
    with Vault.create(around / MUSIC) as vault:
        importer.take_in(vault, family.music)
    shutil.copytree(family.music, around / "Kept", copy_function=shutil.copy2)
    with Vault.create(around / "Kept", in_place=True) as vault:
        scan.scan(vault)
    return around


@pytest.fixture
def around(whole: Path, tmp_path: Path) -> Path:
    return shutil.copytree(whole, tmp_path / whole.name, copy_function=shutil.copy2)


@pytest.fixture
def root(around: Path) -> Path:
    return around / MUSIC


@pytest.fixture
def client(root: Path) -> Iterator[Client]:
    with serving(root) as one:
        yield one


def played(root: Path) -> list[tuple[str, str]]:
    """Every recording's file, and what the page plays of it: the file itself, or what was made of it."""
    with Vault.open(root, read_only=True) as vault:
        ask = "SELECT file_path, coalesce(playable_path, file_path) FROM cx_recording WHERE missing_since IS NULL ORDER BY recording_id"
        return vault.database.execute(ask).fetchall()


# --- what it serves ---


def everything_of(client: Client, root: Path, at: str) -> None:
    status, said, page = client.ask(f"/{at}")
    assert (status, said["content-type"]) == (200, "text/html; charset=utf-8")
    assert client.ask(f"/{at}index.html")[2] == page
    for script in re.findall(r'src="([^"]+)"', page.decode()):
        status, said, data = client.ask(f"/{at}{script}?abc")
        assert (status, said["content-type"]) == (200, "text/javascript; charset=utf-8"), script
        assert data == (root / script).read_bytes()
    assert client.ask(f"/{at}.qaudio/page/app/page.css")[1]["content-type"].startswith("text/css")
    everything = played(root)
    assert len(everything) > 20
    for _, path in everything:
        status, said, data = client.ask(f"/{at}{quote(path)}")
        assert (status, data) == (200, (root / path).read_bytes()), path
        assert said["content-type"].startswith("audio/"), path
    cover = next((root / ".qaudio/covers").rglob("*.jpg")).relative_to(root).as_posix()
    assert client.ask(f"/{at}{quote(cover)}")[1]["content-type"] == "image/jpeg"


def test_a_vault_its_page_and_its_recordings(root: Path, client: Client) -> None:
    everything_of(client, root, "")


def test_a_library_and_each_vault_in_it(around: Path) -> None:
    with serving(around) as client:
        page = client.ask("/")[2]
        assert b"data-library" in page and page == client.ask("/index.html")[2]
        for script in (*re.findall(r'src="([^"]+)"', page.decode()), ".qaudio/library.js"):
            assert client.ask(f"/{script}")[2] == (around / script).read_bytes()
        for name in (MUSIC, "Kept"):
            everything_of(client, around / name, quote(name, safe="") + "/")
        assert client.status(f"/{quote('Elsewhere')}/") == 404


def test_what_a_file_is_goes_by_its_content(tmp_path: Path, family: Family) -> None:
    said = {path.suffix.lower(): media(path) for path in sorted(family.music.rglob("*")) if path.is_file()}  # fmt: skip
    wanted = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".flac": "audio/flac", ".ogg": "audio/ogg", ".wav": "audio/wav", ".aiff": "audio/aiff"}  # fmt: skip
    assert {one: said[one] for one in wanted if one in said} == {one: wanted[one] for one in wanted if one in said}  # fmt: skip
    assert len(set(said) & set(wanted)) > 4
    for name, content in {"a.mp3": b"<script>alert(1)</script>" * 50, "b.m4a": b"", "c.flac": b"%PDF-1.4" + b" " * 9000}.items():  # fmt: skip
        (tmp_path / name).write_bytes(content)
        assert media(tmp_path / name) is None, name


def test_only_scripts_of_the_player_may_run(around: Path) -> None:
    at = quote(MUSIC, safe="")
    with serving(around) as client:
        for host in (client.host, f"localhost:{client.port}"):
            here = f"http://{host}/"
            for page, scripts in {
                "": f"{here}.qaudio/page/ {here}.qaudio/library.js {here}Kept/.qaudio/page/data/ {here}{at}/.qaudio/page/data/",
                f"{at}/": f"{here}{at}/.qaudio/page/",
            }.items():
                said = client.ask(f"/{page}", Host=host)[1]
                policy = dict(
                    part.strip().split(" ", 1)
                    for part in said["content-security-policy"].split(";")
                )
                assert policy["default-src"] == "'none'"
                assert policy["script-src"] == scripts
                assert policy["style-src"] == f"{here}{page}.qaudio/page/app/"
                assert policy["frame-ancestors"] == policy["base-uri"] == policy["form-action"] == "'none'"  # fmt: skip
                assert "unsafe" not in said["content-security-policy"]
        for path in ("/", "/.qaudio/page/app/core.js", "/nothing.mp3"):
            said = client.ask(path)[1]
            assert said["x-content-type-options"] == "nosniff"
            assert said["cross-origin-resource-policy"] == "same-origin"


def test_a_page_of_someone_elses_stays_theirs(root: Path) -> None:
    (root / "index.html").write_text("<h1>Mine</h1><script>alert(1)</script>")
    with serving(root) as client:
        status, _, page = client.ask("/")
        assert status == 200
        assert b'content="qaudio"' in page and b"Mine" not in page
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


@pytest.mark.parametrize("host", ["music.example.com", "127.0.0.1", "127.0.0.1:1", "", "evil@"])
def test_another_name_is_refused(client: Client, host: str) -> None:
    """A site can point its own name at this computer, and its page would then be let in."""
    for name in (host, f"{host}:{client.port}" if "example" in host else host):
        for path in ("/", "/.qaudio/page/data/manifest.js"):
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
    song = "/" + quote(played(root)[0][0])
    for site in ("cross-site", "same-site"):  # (another port of this computer is the same site)
        for path in (song, "/.qaudio/page/data/manifest.js", "/"):
            refused = dict(Sec_Fetch_Site=site, Sec_Fetch_Mode="no-cors", Sec_Fetch_Dest="audio")
            assert client.status(path, **refused) == 403
        framed = dict(Sec_Fetch_Site=site, Sec_Fetch_Mode="navigate", Sec_Fetch_Dest="iframe")
        assert client.status("/", **framed) == 403
        followed = dict(Sec_Fetch_Site=site, Sec_Fetch_Mode="navigate", Sec_Fetch_Dest="document")
        assert client.status("/", **followed) == 200, "a link to the player works"
        assert client.status(song, **followed) == 403
    for site in ("same-origin", "none"):
        assert client.status(song, Sec_Fetch_Site=site) == 200


# --- what it never serves ---


def test_nothing_outside_and_nothing_private(around: Path, root: Path) -> None:
    song = (root / played(root)[0][0]).read_bytes()
    shutil.copytree(root, around / ".hidden vault")
    (around / "Not a vault").mkdir()
    for path in ("../secret.mp3", "beside.mp3", "Not a vault/one.mp3", f"{MUSIC}/.hidden/one.mp3"):
        (around / path).parent.mkdir(exist_ok=True)
        (around / path).write_bytes(song)
    (root / "notes.txt").write_text("private")
    (root / "page.html").write_text("<script>alert(1)</script>")
    (root / "run.js").write_text("alert(1)")
    (root / ".qaudio/logs").mkdir(exist_ok=True)
    (root / ".qaudio/logs/log.txt").write_text("private")
    shutil.copy2(root / ".qaudio/data/qaudio.db", root / "copy.mp3")
    database = ".qaudio/data/qaudio.db"
    inside = [
        "../beside.mp3", "..%2fbeside.mp3", "%2e%2e/beside.mp3", "x/../../beside.mp3", "x/..%5c..%5cbeside.mp3",
        quote(str(around / "beside.mp3")), f"/{quote(str(around / 'beside.mp3'))}", quote(str(around / "beside.mp3"), safe=""),
        ".qaudio/page/../../../beside.mp3", database, ".QAUDIO/data/qaudio.db", f"./{database}", f"/{database}", ".qaudio//data/qaudio.db",
        ".qaudio/page/../data/qaudio.db", ".qaudio/page/%2e%2e/data/qaudio.db", "%2eqaudio/data/qaudio.db", ".qaudio/vault.yaml",
        ".qaudio/names.yaml", ".qaudio/purpose.yaml", ".qaudio/README.txt", ".qaudio/lock", ".qaudio/logs/", ".qaudio/logs/log.txt", ".qaudio/page/", ".qaudio",
        "notes.txt", "page.html", "run.js", "copy.mp3", ".hidden/one.mp3", "%00", "%ff%fe.mp3", "a" * 5000,
    ]  # fmt: skip
    with serving(root) as client:
        for path in (*inside, "../secret.mp3", "../../secret.mp3"):
            assert client.status(f"/{path}") == 404, path
    at = quote(MUSIC, safe="")
    with serving(around) as client:
        for path in (
            *(f"{at}/{one}" for one in inside), at, "beside.mp3", "Not a vault/one.mp3".replace(" ", "%20"), ".hidden%20vault/",
            ".hidden%20vault/.qaudio/page/data/manifest.js", "../secret.mp3", f"{at}/../beside.mp3", f"Kept/../{at}/{quote(played(root)[0][0])}",
            ".qaudio", ".qaudio/page", ".qaudio/page/../../beside.mp3", ".qaudio/data/qaudio.db", f"{quote(MUSIC.upper(), safe='')}/",
        ):  # fmt: skip
            assert client.status(f"/{path}") == 404, path


@pytest.mark.skipif(sys.platform == "win32", reason="links need rights on Windows")
def test_a_link_leads_nowhere_else(root: Path, client: Client) -> None:
    song = (root / played(root)[0][0]).read_bytes()
    (root.parent / "secret.mp3").write_bytes(song)
    (root / "out.mp3").symlink_to(root.parent / "secret.mp3")
    (root / "outside").symlink_to(root.parent)
    (root / ".qaudio/data/song.mp3").write_bytes(song)
    (root / "in.mp3").symlink_to(root / ".qaudio/data/song.mp3")
    (root / ".qaudio/covers/data").symlink_to(root / ".qaudio/data")
    (root / "round.mp3").symlink_to(root / "round.mp3")
    (root / "again.mp3").symlink_to(root / played(root)[0][0])
    for path in ("out.mp3", "outside/secret.mp3", "in.mp3", ".qaudio/covers/data/song.mp3"):
        assert client.status(f"/{path}") == 404, path
    assert client.status("/round.mp3") == 404
    assert client.status("/again.mp3") == 200


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="only where there are pipes")
def test_a_pipe_does_not_hold_it_up(root: Path, client: Client) -> None:
    os.mkfifo(root / "pipe.mp3")
    assert client.status("/pipe.mp3") == 404


# --- parts of a file, and files the browser has ---


def test_a_song_can_be_moved_through(root: Path, client: Client) -> None:
    path = played(root)[0][0]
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
    path = root / played(root)[0][0]
    at = "/" + quote(played(root)[0][0])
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
    for path in ("/", "/nothing.mp3", "/.qaudio/page/app/core.js", "/" + quote(played(root)[0][0])):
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
    data = root / ".qaudio/page/data"
    manifest = (data / "manifest.js").read_text("utf-8")
    old = manifest.replace(f'"version":{index.VERSION}', '"version":0')
    assert old != manifest
    (data / "manifest.js").write_text(old, "utf-8")
    piece = next((data / "songs").glob("*.js"))
    before = piece.read_bytes()
    piece.write_bytes(b"old")
    with serving(root, read_only=True) as client:
        assert client.ask("/.qaudio/page/data/manifest.js")[2] == old.encode()  # as it is
        assert b'content="read-only"' in client.ask("/")[2]
    with serving(root) as client:
        assert client.ask("/.qaudio/page/data/manifest.js")[2] == manifest.encode()
        assert piece.read_bytes() == before
        assert b'content="changes"' in client.ask("/")[2]


def test_it_begins_while_an_import_runs(root: Path) -> None:
    with Vault.open(root), serving(root) as client:
        assert client.status("/") == 200


def test_what_cannot_be_served(tmp_path: Path, around: Path, root: Path) -> None:
    (tmp_path / "empty").mkdir()
    with pytest.raises(QaudioError, match="no qaudio vault"):
        serve.Server(tmp_path / "empty", port=0)
    for port in (-1, 80, 70000):
        with pytest.raises(QaudioError, match="1024"):
            serve.Server(root, port=port)
    with serving(root) as client:
        with pytest.raises(QaudioError, match="in use"):
            serve.Server(root, port=client.port)
        other = serve.Server(root)  # with none asked for, it finds one
        other.server_close()
    (root / "index.html").unlink()
    with pytest.raises(QaudioError, match="qaudio scan"):
        serve.Server(root, port=0, read_only=True)


def test_a_broken_vault_does_not_stop_the_others(around: Path, root: Path) -> None:
    (root / ".qaudio/data/qaudio.db").unlink()
    with serving(around) as client:
        assert client.status("/Kept/") == 200
        [trouble] = client.server.troubles
        assert MUSIC in trouble and "qaudio rebuild" in trouble
    with pytest.raises(QaudioError, match="qaudio rebuild"):
        serve.Server(root, port=0)


def test_a_folder_with_one_vault_in_it(tmp_path: Path, root: Path) -> None:
    (tmp_path / "around").mkdir()
    shutil.move(str(root), tmp_path / "around" / "Songs")
    with serving(tmp_path / "around") as client:
        assert b"data-library" not in client.ask("/")[2]
        assert client.status("/.qaudio/page/data/manifest.js") == 200
    assert sorted(one.name for one in (tmp_path / "around").iterdir()) == ["Songs"]


@pytest.mark.skipif(sys.platform == "win32", reason="Ctrl-C is sent another way on Windows")
def test_the_command(root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    command = [sys.executable, "-u", "-m", "qaudio", "serve", str(root), "--port", "0"]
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


def test_the_player_for_a_server_of_ones_own(around: Path, root: Path) -> None:
    """The same page and policy as here, at any address; and what is done in it is kept."""
    at, address = quote(MUSIC, safe=""), "http://127.0.0.1:9/of/mine/"
    player = commands.Player()
    above, own = player.page(around, address), player.page(root, f"{address}{at}/")
    with serving(around) as client:
        for path, page in (("/", above), (f"/{at}/", own)):
            _, headers, body = client.ask(path)
            assert page and page.body == body and page.file == "index.html"
            assert page.policy == headers["content-security-policy"].replace(
                f"http://{client.host}/", address
            )
    assert player.page(around / "nothing", address) is None
    mark = commands.recordings(root)[0].fingerprint[:16]
    asked = b'{"stars": {"%s": ["2026-12-20T10:00:00.000Z", 3]}}' % mark.encode()
    assert commands.Player(read_only=True).change(root, asked)[0] == 403
    assert commands.recordings(root)[0].stars is None
    assert player.change(root, asked)[0] == 200 and commands.recordings(root)[0].stars == 3
    assert player.change(root, b" " * (commands.LARGEST_CHANGE + 1))[0] == 413
    assert player.change(around, asked)[0] == 404
    assert set(commands.OPEN) == set(serve.OPEN)
    for player, mark in (
        (commands.Player(read_only=True), b'content="read-only">'),
        (commands.Player(around=True), b'content="changes" data-around>'),
    ):
        page = player.page(around, address)
        assert page and b'<meta name="qaudio-served" ' + mark in page.body
