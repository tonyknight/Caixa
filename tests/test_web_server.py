"""Caixa's own web server (`caixa.web`): signing in, the window, calls, events and box files."""

from __future__ import annotations

import http.client
import json
import threading
import time
from pathlib import Path
from typing import Any, Iterator, Optional

import pytest
from fixtures import family

from caixa import web
from caixa.service import Service


class Browser:
    """A plain HTTP client that keeps the session cookie, like a browser tab."""

    def __init__(self, port: int) -> None:
        self.port = port
        self.cookie = ""

    def ask(
        self,
        method: str,
        path: str,
        body: Optional[bytes] = None,
        headers: Optional[dict[str, str]] = None,
        cookie: bool = True,
    ) -> tuple[int, dict[str, str], bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        sent = {"Host": f"127.0.0.1:{self.port}", **(headers or {})}
        if cookie and self.cookie:
            sent["Cookie"] = self.cookie
        connection.request(method, path, body=body, headers=sent)
        reply = connection.getresponse()
        data = reply.read()
        found = {k.lower(): v for k, v in reply.getheaders()}
        connection.close()
        return reply.status, found, data

    def rpc(self, method: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        body = json.dumps({"method": method, "params": params or {}}).encode()
        status, _, data = self.ask(
            "POST", "/api/caixa/rpc", body, {"Content-Type": "application/json"}
        )
        assert status == 200, data
        return dict(json.loads(data))


@pytest.fixture
def running(tmp_path: Path) -> Iterator[tuple[web.CaixaServer, Browser, Service]]:
    service = Service(roots=[tmp_path])
    service.box_create(str(tmp_path / "Box"), name="Web box", owner=family.OWNER.name)
    server = web.CaixaServer(service, 0, inbox_poll=0.2)
    server.start()
    browser = Browser(server.port)
    yield server, browser, service
    server.stop()
    service.close()


def test_it_listens_on_this_computer_only_and_its_address_opens_in_any_browser(running) -> None:
    server, _, _ = running
    assert server.server_address[0] == "127.0.0.1"
    assert server.link == f"http://127.0.0.1:{server.port}/"


def test_there_is_no_sign_in_any_browser_on_this_computer_is_answered(running) -> None:
    server, browser, _ = running
    for path in ("/", "/app/app.js", "/api/caixa/status"):
        status, _, _ = browser.ask("GET", path)
        assert status == 200, path
    status, _, _ = browser.ask("POST", "/api/caixa/rpc", b'{"method": "box.status", "params": {}}', {"Content-Type": "application/json"})  # fmt: skip
    assert status == 200
    assert browser.ask("GET", "/sign-in?ticket=old")[0] == 404  # (the old link opens nothing: the address does)


def test_a_page_of_another_site_is_not_answered(running) -> None:
    _, browser, _ = running
    for how in ("same-origin", "none"):  # (the window itself, or an address typed or bookmarked)
        assert browser.ask("GET", "/", headers={"Sec-Fetch-Site": how})[0] == 200
    for how in ("cross-site", "same-site"):
        assert browser.ask("GET", "/", headers={"Sec-Fetch-Site": how})[0] == 403, how
        assert browser.ask("GET", "/box/index.html", headers={"Sec-Fetch-Site": how})[0] == 403, how


def test_another_host_name_is_refused_even_signed_in(running) -> None:
    _, browser, _ = running
    status, _, _ = browser.ask("GET", "/", headers={"Host": "evil.example:80"})
    assert status == 421


def test_the_window_is_caixas_own_with_no_deepseek_and_a_strict_policy(running) -> None:
    _, browser, _ = running
    status, headers, page = browser.ask("GET", "/")
    assert status == 200 and b"<title>Caixa</title>" in page
    assert b"DeepSeek" not in page and b"dsh" not in page.lower()
    policy = headers["content-security-policy"]
    assert "script-src 'self'" in policy and "frame-ancestors 'none'" in policy
    assert "unsafe-inline" not in policy
    status, headers, script = browser.ask("GET", "/app/app.js")
    assert status == 200 and headers["content-type"].startswith("text/javascript")
    assert b"__ModuleLoader__" not in script and b"@deepseek-ai" not in script
    status, headers, _ = browser.ask("GET", "/app/app.css")
    assert status == 200 and headers["content-type"].startswith("text/css")
    assert browser.ask("GET", "/app/../web.py")[0] == 404


def test_the_mail_windows_are_caixas_page_at_their_own_address(running) -> None:
    _, browser, _ = running
    for address in ("/mail/clean", "/mail/sort"):
        status, headers, page = browser.ask("GET", address)
        assert status == 200 and b'<script src="/app/app.js"></script>' in page, address
        assert "script-src 'self'" in headers["content-security-policy"]
    assert browser.ask("GET", "/mail/other")[0] == 404


def test_calls_answer_as_the_window_expects(running) -> None:
    _, browser, _ = running
    assert browser.rpc("box.status")["result"]["name"] == "Web box"
    refused = browser.rpc("people.rename", {"person": 999, "name": "X"})
    assert refused["ok"] is False and refused["error"]["kind"] == "not_found"
    assert refused["error"]["data"]["kind"] == "not_found"
    unknown = browser.rpc("no.such")
    assert unknown["error"]["kind"] == "unknown_method"
    info = browser.rpc("worker.info")["result"]
    assert "people.delete" in info["methods"]


def test_a_change_must_be_json_from_this_window(running) -> None:
    server, browser, _ = running
    form = browser.ask("POST", "/api/caixa/rpc", b"method=box.reset", {"Content-Type": "application/x-www-form-urlencoded"})  # fmt: skip
    assert form[0] == 400
    elsewhere = browser.ask(
        "POST", "/api/caixa/rpc", b'{"method": "box.status"}',
        {"Content-Type": "application/json", "Origin": "http://evil.example"},
    )  # fmt: skip
    assert elsewhere[0] == 403
    here = browser.ask(
        "POST", "/api/caixa/rpc", b'{"method": "box.status"}',
        {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{server.port}"},
    )  # fmt: skip
    assert here[0] == 200
    assert (
        browser.ask("POST", "/api/caixa/rpc", b"{nope", {"Content-Type": "application/json"})[0]
        == 400
    )


def test_the_status_says_the_window_is_caixas(running) -> None:
    _, browser, _ = running
    status, _, body = browser.ask("GET", "/api/caixa/status")
    assert status == 200 and json.loads(body) == {"worker": "running", "shell": True}


def test_box_files_are_served_at_their_own_address(running, tmp_path: Path) -> None:
    _, browser, _ = running
    box = tmp_path / "Box"
    (box / "People" / "Ana Costa").mkdir(parents=True)
    (box / "People" / "Ana Costa" / "Ana Costa.html").write_text("<p>Olá</p>", encoding="utf-8")
    (box / "People" / "Ana Costa" / "voice.m4a").write_bytes(bytes(range(256)) * 4)
    (box / "notes.bin").write_bytes(b"\0\1")
    status, headers, page = browser.ask("GET", "/box/People/Ana%20Costa/Ana%20Costa.html")
    assert status == 200 and page.decode() == "<p>Olá</p>"
    assert headers["content-type"] == "text/html; charset=utf-8"
    policy = headers["content-security-policy"]
    for script in web.page_script_hashes():
        assert f"'{script}'" in policy
    assert "default-src 'none'" in policy and headers["x-content-type-options"] == "nosniff"
    assert "frame-src 'self'" in policy  # a conversation shown over its person's page
    # seeking in a recording
    status, headers, part = browser.ask("GET", "/box/People/Ana%20Costa/voice.m4a", headers={"Range": "bytes=10-19"})  # fmt: skip
    assert status == 206 and part == bytes(range(10, 20))
    assert headers["content-range"] == "bytes 10-19/1024"
    status, _, _ = browser.ask("GET", "/box/People/Ana%20Costa/voice.m4a", headers={"Range": "bytes=5000-"})  # fmt: skip
    assert status == 416
    status, headers, _ = browser.ask("HEAD", "/box/People/Ana%20Costa/voice.m4a")
    assert status == 200 and headers["content-length"] == "1024"
    # anything else is a download
    _, headers, _ = browser.ask("GET", "/box/notes.bin")
    assert headers["content-disposition"].startswith("attachment;")


def test_the_box_files_never_reach_caixas_own_data_or_outside_the_box(
    running, tmp_path: Path
) -> None:
    _, browser, _ = running
    (tmp_path / "secret.txt").write_text("no", encoding="utf-8")
    for path in ("/box/.caixa/owner.json", "/box/.caixa/caixa.sqlite", "/box/../secret.txt",
                 "/box/%2e%2e/secret.txt", "/box/missing.html"):  # fmt: skip
        status, _, body = browser.ask("GET", path)
        assert status in (403, 404), (path, status)
        assert b"no" != body


def test_page_script_hashes_are_those_of_the_templates_the_pages_carry() -> None:
    """Chattr's tests check that each page carries its template unchanged but for the last newline;
    the policy's hashes are of exactly that text."""
    import base64
    import hashlib

    import chattr

    chattrs = Path(chattr.__file__).resolve().parent / "templates"
    caixas = Path(web.__file__).resolve().parent / "documents" / "templates"
    socials = Path(web.__file__).resolve().parent / "social" / "templates"
    folders = {"chattr": chattrs, "caixa": caixas, "social": socials}
    assert len(web.page_script_hashes()) == len(
        web.PAGE_SCRIPTS
    )  # (one hash for each script, in order)
    for (name, _start, where), listed in zip(
        web.PAGE_SCRIPTS, web.page_script_hashes(), strict=True
    ):
        folder = folders[where]
        text = (folder / name).read_text(encoding="utf-8").removesuffix("\n")
        digest = base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()
        assert listed == f"sha256-{digest}"


def test_a_box_file_says_whether_the_box_is_open_read_only(tmp_path: Path) -> None:
    """The pages read it to offer no tool that changes the box (the service refuses the change anyway)."""
    for read_only, mode in ((False, "writable"), (True, "read-only")):
        folder = tmp_path / mode
        folder.mkdir()
        Service(roots=[folder]).box_create(
            str(folder / "Box"), name="Web box", owner=family.OWNER.name
        )
        (folder / "Box" / "page.html").write_text("<p>x</p>", encoding="utf-8")
        service = Service(read_only=read_only, roots=[folder])
        service.box_open(str(folder / "Box"))
        server = web.CaixaServer(service, 0, inbox_poll=0.2)
        server.start()
        try:
            browser = Browser(server.port)
            _, headers, _ = browser.ask("GET", "/box/page.html")
            assert f"caixa-mode={mode};" in headers["set-cookie"]
            status = browser.rpc("box.status")
            assert status["result"]["read_only"] is read_only
        finally:
            server.stop()
            service.close()


def test_notifications_reach_an_open_event_stream(running) -> None:
    server, browser, service = running
    connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=20)
    connection.request("GET", "/api/caixa/events", headers={"Host": f"127.0.0.1:{server.port}", "Cookie": browser.cookie})  # fmt: skip
    reply = connection.getresponse()
    assert reply.status == 200 and reply.getheader("Content-Type").startswith("text/event-stream")
    assert reply.fp.readline().startswith(b"event: worker.state")
    reply.fp.readline()
    reply.fp.readline()
    seen: list[bytes] = []

    def read() -> None:
        for _ in range(4):
            seen.append(reply.fp.readline())

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    time.sleep(0.2)
    server.broadcast("job.finished", {"job": 1, "status": "done"})
    reader.join(5)
    assert b"event: job.finished\n" in seen
    assert any(line.startswith(b"data: ") and b'"status":"done"' in line for line in seen)
    connection.close()


def test_the_built_window_is_up_to_date_with_its_sources() -> None:
    """`web/scripts/build-app.mjs` records the digest of the sources it built from; change the
    interface without rebuilding it and this fails (run `pnpm run build` in web/)."""
    import hashlib

    sources = Path(__file__).resolve().parents[1] / "web"
    if not sources.is_dir():
        pytest.skip("not a checkout")
    digest = hashlib.sha256()

    def walk(folder: Path) -> None:
        for path in sorted(folder.iterdir(), key=lambda p: p.name):
            if path.is_dir():
                walk(path)
            else:
                digest.update(path.relative_to(sources).as_posix().encode())
                digest.update(b"\0")
                digest.update(path.read_bytes())
                digest.update(b"\0")

    walk(sources / "src" / "app")
    walk(sources / "src" / "client")
    built = json.loads((web.APP / "build.json").read_text(encoding="utf-8"))
    assert (
        built["sources"] == digest.hexdigest()
    ), "rebuild Caixa's window: cd web && pnpm run build"


def test_a_page_drawn_with_an_older_script_gets_the_current_one(running, tmp_path: Path) -> None:
    """Pages are drawn at import; Caixa's scripts change with Caixa. An index page drawn with an
    earlier index script (whose hash the policy no longer lists, so the browser would not run it)
    is served with the current one, so its categories, sorting and naming keep working."""
    import base64
    import hashlib
    import re

    import chattr

    _, browser, _ = running
    current = (Path(chattr.__file__).resolve().parent / "templates" / "index.js").read_text(
        encoding="utf-8"
    )
    older = '/* The box\'s index: a category at a time, and sorting people into categories. */\n(function () { var CAIXA = location.pathname === "/api/caixa/box"; })();'
    words = "x" * 600_000  # a long page: the script is near its end
    (tmp_path / "Box" / "index.html").write_text(
        f"<!DOCTYPE html><html><body><p>{words}</p><p>&lt;script&gt;not a script&lt;/script&gt;</p>"
        f"<script>{older}</script></body></html>",
        encoding="utf-8",
    )
    status, headers, page = browser.ask("GET", "/box/index.html")
    assert status == 200
    text = page.decode("utf-8")
    (script,) = re.findall(r"<script>(.*?)</script>", text, re.S)
    assert script == current.removesuffix("\n")
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    assert f"'sha256-{digest}'" in headers["content-security-policy"]
    assert int(headers["content-length"]) == len(page)
    assert words in text and "&lt;script&gt;not a script&lt;/script&gt;" in text
    # a page with no script, or a script that is not one of Caixa's, is sent as it is
    (tmp_path / "Box" / "plain.html").write_text(
        "<p>hi</p><script>alert(1)</script>", encoding="utf-8"
    )
    assert browser.ask("GET", "/box/plain.html")[2] == b"<p>hi</p><script>alert(1)</script>"


def test_a_connection_the_browser_closes_is_not_printed(running, capsys) -> None:
    """A browser closing an idle connection is not an error worth a traceback in the terminal."""
    server, _, _ = running
    for closed in (
        ConnectionResetError(54, "Connection reset by peer"),
        BrokenPipeError(32, "Broken pipe"),
    ):
        try:
            raise closed
        except OSError:
            server.handle_error(None, ("127.0.0.1", 50094))
    assert capsys.readouterr().err == ""
    try:
        raise ValueError("something else went wrong")
    except ValueError:
        server.handle_error(None, ("127.0.0.1", 50094))
    assert "something else went wrong" in capsys.readouterr().err


# --- PDFs (ticket 20261124-15) ---------------------------------------------------------------------


def test_a_pdf_is_shown_by_the_browser(running, tmp_path: Path) -> None:
    _, browser, _ = running
    folder = tmp_path / "Box" / "Documents" / "PDF" / "2024" / "Banco Atlântico"
    folder.mkdir(parents=True)
    pdf = b"%PDF-1.4\n" + bytes(range(256)) * 8
    (folder / "(2024-11-30) Checking Statement - Banco Atlântico.pdf").write_bytes(pdf)
    path = "/box/Documents/PDF/2024/Banco%20Atl%C3%A2ntico/(2024-11-30)%20Checking%20Statement%20-%20Banco%20Atl%C3%A2ntico.pdf"
    status, headers, body = browser.ask("GET", path)
    assert status == 200 and body == pdf
    assert headers["content-type"] == "application/pdf"
    assert "content-disposition" not in headers  # shown, not downloaded
    assert headers["content-security-policy"] == web.PDF_CSP
    assert "frame-ancestors 'self'" in web.PDF_CSP and "script-src" not in web.PDF_CSP
    assert headers["x-content-type-options"] == "nosniff" and headers["accept-ranges"] == "bytes"
    status, headers, part = browser.ask("GET", path, headers={"Range": "bytes=0-7"})
    assert status == 206 and part == b"%PDF-1.4"


def test_the_document_script_begins_as_listed() -> None:
    names = [name for name, *_ in web.PAGE_SCRIPTS]
    at = names.index("document.js")
    assert names[at:at + 3] == ["document.js", "documents-index.js", "document-edit.js"]
    assert names[-1] == "social.js"  # (the Social pages' script, Social ticket 20261210-09)
    for name, start, text in zip(
        names, (s for _, s, *_ in web.PAGE_SCRIPTS), (t for _, t in web.page_scripts())
    ):
        assert text.startswith(start), name


def test_a_page_with_an_older_document_script_gets_the_current_one(running, tmp_path: Path) -> None:
    _, browser, _ = running
    box = tmp_path / "Box" / "Documents" / "PDF" / "2024"
    box.mkdir(parents=True, exist_ok=True)
    old = "/* Documents, over the page: an older version */ var x = 1;"
    (box / "Banco.html").write_text(f"<p>cards</p><script>{old}</script>", encoding="utf-8")
    status, headers, page = browser.ask("GET", "/box/Documents/PDF/2024/Banco.html")
    assert status == 200 and old.encode() not in page
    current = dict(web.page_scripts())[b"/* Documents, over the page"]
    assert current in page


def test_every_method_can_be_asked_for_over_the_web() -> None:
    """The web server refuses a method name with an underscore or a digit: none of ours has one."""
    from caixa import web
    from caixa.service import Service

    refused = [name for name in Service.METHODS if not web.METHOD_NAME.match(name)]
    assert refused == []


def _library(running, tmp_path: Path) -> Path:
    """A folder of leftover PDFs, scanned: the sidecar lists them."""
    import pymupdf

    _, _, service = running
    folder = tmp_path / "pdfs"
    folder.mkdir()
    for name in ("Receipt.pdf", "(2024-03-12) Bill (Rui Pereira).pdf"):
        document = pymupdf.open()
        document.new_page().insert_text((72, 72), name)
        document.save(folder / name)
        document.close()
    job = service.call("library.scan", {"folder": str(folder)})
    assert service.wait(job["id"], 60)["status"] == "done"
    return folder


def test_library_pdfs_are_served_by_number_only_while_the_sidecar_lists_them(running, tmp_path: Path) -> None:
    _, browser, service = running
    folder = _library(running, tmp_path)
    files = {f["name"]: f["id"] for f in service.call("library.status", {})["files"]}
    status, headers, body = browser.ask("GET", f"/library/{files['Receipt.pdf']}")
    assert status == 200 and body == (folder / "Receipt.pdf").read_bytes()
    assert headers["content-type"] == "application/pdf" and "content-disposition" not in headers
    status, headers, part = browser.ask("GET", f"/library/{files['Receipt.pdf']}", headers={"Range": "bytes=0-3"})
    assert status == 206 and part == b"%PDF"
    for path in ("/library/", "/library/999", "/library/abc", "/library/1/../2", "/library/-1", f"/library/{files['Receipt.pdf']}x"):
        status, _, _ = browser.ask("GET", path)
        assert status == 404, path


def test_a_library_pdf_is_refused_to_another_site_and_when_it_is_no_longer_in_its_folder(running, tmp_path: Path) -> None:
    _, browser, service = running
    folder = _library(running, tmp_path)
    number = service.call("library.status", {})["files"][0]["id"]
    status, _, _ = browser.ask("GET", f"/library/{number}", headers={"Sec-Fetch-Site": "cross-site"})
    assert status == 403
    status, _, _ = browser.ask("GET", f"/library/{number}", headers={"Host": "evil.example"})
    assert status in (403, 421)
    first = service.call("library.status", {})["files"][0]
    (folder / first["name"]).unlink()  # (gone from the folder: nothing to serve)
    status, _, _ = browser.ask("GET", f"/library/{number}")
    assert status == 404
    link = folder / first["name"]
    link.symlink_to(tmp_path / "Box" / ".caixa" / "owner.json")  # (a link to the box's own data)
    status, _, body = browser.ask("GET", f"/library/{number}")
    assert status == 404 and b"owner" not in body


def test_box_file_does_not_eagerly_read_content_and_page_scripts_cache_by_mtime(
    running, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, browser, service = running
    box = tmp_path / "Box"
    (box / "note.txt").write_text("hello plain world", encoding="utf-8")

    monkeypatch.setattr(
        service,
        "browse_file",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("browse_file must not be called")),
    )
    status, _, body = browser.ask("GET", "/box/note.txt")
    assert status == 200 and body == b"hello plain world"

    # page_scripts caches disk reads until an underlying script mtime/size changes
    web._clear_script_cache()  # type: ignore[attr-defined]
    reads = 0
    real_read_bytes = Path.read_bytes

    def counting_read(self: Path) -> bytes:
        nonlocal reads
        if self.name in {name for name, _, _ in web.PAGE_SCRIPTS}:
            reads += 1
        return real_read_bytes(self)

    monkeypatch.setattr(Path, "read_bytes", counting_read)
    first = web.page_scripts()
    second = web.page_scripts()
    assert first == second and reads == len(web.PAGE_SCRIPTS)

    # Bumping an underlying script's mtime invalidates the cache automatically
    real_stat = Path.stat

    def bumped_stat(self: Path, *args: Any, **kwargs: Any) -> Any:
        st = real_stat(self, *args, **kwargs)
        if self.name == "index.js":
            class Bumped:
                st_mtime_ns = st.st_mtime_ns + 1
                st_size = st.st_size
            return Bumped()
        return st

    monkeypatch.setattr(Path, "stat", bumped_stat)
    web.page_scripts()
    assert reads == 2 * len(web.PAGE_SCRIPTS)


def test_etag_304_cache_control_and_gzip_for_static_and_box_files(running, tmp_path: Path) -> None:
    import gzip

    _, browser, _ = running
    box = tmp_path / "Box"
    big_text = "Linha de mensagem longa.\n" * 60
    (box / "long.html").write_text(f"<!DOCTYPE html><body><p>{big_text}</p></body>", encoding="utf-8")
    (box / "small.txt").write_text("short", encoding="utf-8")
    (box / "audio.m4a").write_bytes(bytes(range(256)) * 4)

    # /app/* and /box/* carry Cache-Control: no-cache + ETag and answer 304 on If-None-Match
    status, headers, body = browser.ask("GET", "/app/app.js", headers={"Accept-Encoding": "gzip"})
    assert status == 200
    assert headers["cache-control"] == "no-cache"
    assert "etag" in headers and "gzip" in headers.get("content-encoding", "")
    assert "accept-encoding" in headers.get("vary", "").lower()
    assert gzip.decompress(body) == (web.APP / "app.js").read_bytes()

    status304, _, body304 = browser.ask(
        "GET", "/app/app.js", headers={"If-None-Match": headers["etag"]}
    )
    assert status304 == 304 and body304 == b""

    # /box/* HTML gzip + ETag + 304
    status, headers, gz_html = browser.ask("GET", "/box/long.html", headers={"Accept-Encoding": "gzip"})
    assert status == 200 and headers["cache-control"] == "no-cache"
    assert headers.get("content-encoding") == "gzip"
    assert big_text.encode("utf-8") in gzip.decompress(gz_html)
    status304, _, body304 = browser.ask(
        "GET", "/box/long.html", headers={"If-None-Match": headers["etag"]}
    )
    assert status304 == 304 and body304 == b""

    # Small (< 512B) text and Range requests are not gzipped; binary media stays uncompressed
    status, headers, _ = browser.ask("GET", "/box/small.txt", headers={"Accept-Encoding": "gzip"})
    assert status == 200 and "content-encoding" not in headers
    status, headers, part = browser.ask(
        "GET", "/box/audio.m4a", headers={"Accept-Encoding": "gzip", "Range": "bytes=0-15"}
    )
    assert status == 206 and "content-encoding" not in headers and len(part) == 16

    # /api/caixa/* retains Cache-Control: no-store
    status, headers, _ = browser.ask("GET", "/api/caixa/status")
    assert status == 200 and headers["cache-control"] == "no-store"
