"""Caixa's own web server: the collection and authoring window, on this computer only.

`caixa serve` runs this. It is plain Python (the standard library's HTTP server, one thread per
request) and calls the service layer in-process, so running Caixa needs neither Node.js nor DeepSeek
Harness. It serves:

- `GET  /`, `/app/…`         Caixa's window (built from `web/src` into `caixa/data/web`);
- `GET  /mail/clean|sort`    the same page, showing the Clean mail or Sort mail window;
- `POST /api/caixa/rpc`      `{"method": "box.status", "params": {}}` → `{"ok": true, "result": …}`
                              or `{"ok": false, "error": {"code", "message", "kind", "data"}}`;
- `GET  /api/caixa/events`   the service's notifications as server-sent events;
- `GET  /api/caixa/status`   `{"worker": "running", "shell": true}`;
- `POST /box/Photos/.qfoto/changes`  what the photo gallery asks about its albums (qfoto does it);
- `GET|HEAD /box/<path>`     a file of the open box at its own address, so the box's pages and their
                              relative links work unchanged (`.caixa/` and anything outside the box
                              are refused).

Protection: it listens on 127.0.0.1 only; a request must name this computer and port in its Host
header (against DNS rebinding); a request another site makes in the browser (`Sec-Fetch-Site`) is
refused; a change (POST) must be JSON, and come from this window when it says where from. There is
no sign-in: the address opens in any browser on this computer.
Box files are sent under a Content-Security-Policy that admits no scripts but the pages' own (by
their hashes) and `nosniff`; the photo gallery under a policy of its own, which lets in the scripts of
its library (`Photos/.qfoto/`) and nothing else, and the pages of audio and video likewise (`Audio/`, `Video/`), and that
of the notes (`Obsidian/.reader/`); audio and video answer `Range` requests so they can seek.

A later presentation mode (read-only, on a port of its own) is meant to reuse this with the
service opened read-only.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import mimetypes
import queue
import re
import threading
import traceback
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Optional
from urllib.parse import quote, unquote, urlsplit

from caixa import photos
from caixa.obsidian import served as notes
from caixa.service import Service, ServiceError
from caixa.vaults import player
from caixa.worker import INTERNAL, INVALID_PARAMS, REFUSED, UNKNOWN_METHOD, Worker

if TYPE_CHECKING:
    from qaudio.commands import Page as PlayerPage  # (qvideo's is the same)
    from qfoto.commands import Page

#: Caixa's window, as built by `web/scripts/build-app.mjs`.
APP = Path(__file__).resolve().parent / "data" / "web"
APP_FILES = {"app.js": "text/javascript", "app.css": "text/css"}
#: The mail windows (Clean mail, Sort mail): Caixa's page at their own addresses, opened in a window
#: of their own; the page picks what to show by its address.
MAIL_WINDOWS = ("/mail/clean", "/mail/sort")
METHOD_NAME = re.compile(r"^[a-z][a-z.]*[a-zA-Z]$")
MAX_REQUEST = 10_000_000
HEARTBEAT = 15.0
CHUNK = 1 << 20
#: Files shown in the browser; anything else is offered as a download.
INLINE = re.compile(
    r"^(text/html|text/plain|application/pdf|image/(png|jpeg|gif|webp|bmp|avif)|audio/[\w.+-]+|"
    r"video/[\w.+-]+)$"
)
#: A PDF is not one of the box's pages: it is drawn by the browser's own viewer, which a page's
#: policy (no plugins, no scripts but the pages') would stop. It may be shown only by the box's own
#: pages (in the document overlay) and on its own.
PDF_CSP = "frame-ancestors 'self'"

APP_CSP = "; ".join(
    [
        "default-src 'none'", "script-src 'self'", "style-src 'self'", "img-src 'self' data:",
        "connect-src 'self'", "frame-src 'self'", "font-src 'self'", "base-uri 'none'",
        "form-action 'none'", "frame-ancestors 'none'",
    ]
)  # fmt: skip


#: The scripts the box's pages carry inline (Chattr's templates), and how each begins: its first
#: words have not changed between versions, so a page drawn with an older one is recognised.
PAGE_SCRIPTS = (
    ("lightbox.js", b"/* Pictures, full size", "chattr"),
    ("index.js", b"/* The box's index:", "chattr"),
    ("conversation.js", b"/* Conversations, over the page", "chattr"),
    ("person.js", b"/* A person's page:", "chattr"),
    ("find.js", b"/* The box's find box:", "chattr"),
    ("document.js", b"/* Documents, over the page", "caixa"),
    ("documents-index.js", b"/* The documents' index", "caixa"),
    ("document-edit.js", b"/* Documents, corrected by their owner", "caixa"),
    ("social.js", b"/* Social pages: the box's left bar", "social"),
)
#: The scripts sit at the end of a page; only this much of its end is looked at.
SCRIPT_TAIL = 512 * 1024


_SCRIPT_LOCK = threading.Lock()
_SCRIPT_CACHE: Optional[
    tuple[tuple[tuple[int, int], ...], list[tuple[bytes, bytes]], list[str], str]
] = None
GZIP_MIN_BYTES = 512


def _clear_script_cache() -> None:
    """Reset the in-memory `page_scripts()` cache (for tests)."""
    global _SCRIPT_CACHE
    with _SCRIPT_LOCK:
        _SCRIPT_CACHE = None


def _script_paths() -> list[tuple[bytes, Path]]:
    import chattr

    folders = {
        "chattr": Path(chattr.__file__).resolve().parent / "templates",
        "caixa": Path(__file__).resolve().parent / "documents" / "templates",
        "social": Path(__file__).resolve().parent / "social" / "templates",
    }
    return [(start, folders[where] / name) for name, start, where in PAGE_SCRIPTS]


def _script_bundle() -> tuple[list[tuple[bytes, bytes]], list[str], str]:
    """Cached `(scripts, csp_hashes, version_token)`, reloaded automatically when mtime/size changes."""
    global _SCRIPT_CACHE
    located = _script_paths()
    stamp = tuple((st.st_mtime_ns, st.st_size) for st in (path.stat() for _, path in located))
    with _SCRIPT_LOCK:
        if _SCRIPT_CACHE is not None and _SCRIPT_CACHE[0] == stamp:
            return _SCRIPT_CACHE[1], _SCRIPT_CACHE[2], _SCRIPT_CACHE[3]
    scripts: list[tuple[bytes, bytes]] = []
    hashes: list[str] = []
    digest = hashlib.sha256()
    for start, path in located:
        text = path.read_bytes()
        trimmed = text[:-1] if text.endswith(b"\n") else text
        scripts.append((start, trimmed))
        raw_hash = hashlib.sha256(trimmed).digest()
        hashes.append("sha256-" + base64.b64encode(raw_hash).decode())
        digest.update(raw_hash)
    token = digest.hexdigest()[:16]
    with _SCRIPT_LOCK:
        _SCRIPT_CACHE = (stamp, scripts, hashes, token)
    return scripts, hashes, token


def page_scripts() -> list[tuple[bytes, bytes]]:
    """(how it begins, its current text) for each page script, as the pages hold it: as Jinja
    includes it, without its last newline."""
    return list(_script_bundle()[0])


def page_script_hashes() -> list[str]:
    """The SHA-256 of each script the box's pages carry (Chattr's lightbox, index and conversation
    scripts, Caixa's document overlay), in the form a Content-Security-Policy takes."""
    return list(_script_bundle()[1])


def current_scripts(tail: bytes, scripts: list[tuple[bytes, bytes]]) -> bytes:
    """The end of a page with each of Caixa's scripts in it replaced by its current text.

    Pages are drawn at import, and Caixa's scripts change with Caixa: a page drawn with an older
    script would be refused by the policy (it lists only the current scripts' hashes), and its
    categories, sorting and pictures would stop working until the pages were drawn again. Only a
    `<script>` whose text begins as one of Caixa's does is replaced; a message's own text cannot
    hold one, since everything a message says is escaped."""

    def swap(match: "re.Match[bytes]") -> bytes:
        body = match.group(1)
        for start, text in scripts:
            if body.startswith(start):
                return b"<script>" + text + b"</script>"
        return match.group(0)

    return re.sub(rb"<script>(.*?)</script>", swap, tail, flags=re.S)


def box_csp() -> str:
    scripts = " ".join(f"'{h}'" for h in page_script_hashes())
    return "; ".join(
        [
            "default-src 'none'", f"script-src {scripts}", "connect-src 'self'",
            "img-src 'self' data:", "media-src 'self'", "frame-src 'self'",
            "style-src 'unsafe-inline'",
            "font-src 'self'", "frame-ancestors 'self'", "base-uri 'none'", "form-action 'none'",
        ]
    )  # fmt: skip


def parse_range(header: str, size: int) -> Any:
    """`Range: bytes=…` for a file of `size` bytes: (start, end) inclusive, "unsatisfiable", or
    None when the header cannot be used (the whole file is sent)."""
    found = re.match(r"^bytes=(\d*)-(\d*)$", header.strip())
    if not found or (found[1] == "" and found[2] == ""):
        return None
    if found[1] == "":
        start, end = max(0, size - int(found[2])), size - 1
    else:
        start = int(found[1])
        end = size - 1 if found[2] == "" else min(int(found[2]), size - 1)
    if size == 0 or start >= size or start > end:
        return "unsatisfiable"
    return start, end


class _Notifications(Worker):
    """The worker's notifications (job progress, jobs finished, the inbox changing), sent to every
    open event stream instead of to standard output."""

    def __init__(self, service: Service, server: "CaixaServer", inbox_poll: float) -> None:
        self.server = server
        super().__init__(service, io.StringIO(), inbox_poll=inbox_poll)

    def _send(self, message: dict[str, Any]) -> None:
        if "method" in message and "id" not in message:
            self.server.broadcast(str(message["method"]), message.get("params"))

    def answer(self, name: str, params: dict[str, Any]) -> dict[str, Any]:
        """One call, in the form the window reads."""
        try:
            return {"ok": True, "result": self._dispatch(name, params)}
        except ServiceError as error:
            code = {"unknown_method": UNKNOWN_METHOD, "invalid_params": INVALID_PARAMS}.get(
                error.kind, REFUSED
            )
            data = {"kind": error.kind, **error.data}
            return {
                "ok": False,
                "error": {"code": code, "message": str(error), "kind": error.kind, "data": data},
            }
        except Exception as error:
            traceback.print_exc(file=sys.stderr)
            return {
                "ok": False,
                "error": {"code": INTERNAL, "message": f"Internal error: {error}",
                          "kind": "internal", "data": {"kind": "internal"}},
            }  # fmt: skip


class CaixaServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        """A browser closing a connection (an idle one, a page left mid-load) is not an error:
        nothing is printed for it. Anything else is reported as `socketserver` does."""
        if isinstance(
            sys.exc_info()[1],
            (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, TimeoutError),
        ):
            return
        super().handle_error(request, client_address)

    def __init__(self, service: Service, port: int = 0, inbox_poll: float = 2.0) -> None:
        super().__init__(("127.0.0.1", port), _Handler)
        self.service = service
        self.port = int(self.server_address[1])
        self.box_policy = box_csp()
        self._streams: list["queue.Queue[Optional[str]]"] = []
        self._streams_lock = threading.Lock()
        self.notifications = _Notifications(service, self, inbox_poll)
        self._watcher = threading.Thread(
            target=self.notifications._watch_inbox, name="caixa-inbox", daemon=True
        )

    @property
    def link(self) -> str:
        """Caixa's address: it opens in any browser on this computer."""
        return f"http://127.0.0.1:{self.port}/"

    def start(self) -> threading.Thread:
        self._watcher.start()
        thread = threading.Thread(target=self.serve_forever, name="caixa-web", daemon=True)
        thread.start()
        return thread

    def stop(self) -> None:
        self.notifications._stop.set()
        with self._streams_lock:
            for stream in self._streams:
                stream.put(None)
        self.shutdown()
        self.server_close()

    # --- Event streams ----------------------------------------------------------------------

    def broadcast(self, name: str, payload: Any) -> None:
        data = json.dumps(payload, ensure_ascii=False, default=str, separators=(",", ":"))
        text = f"event: {name}\ndata: {data}\n\n"
        with self._streams_lock:
            for stream in self._streams:
                stream.put(text)

    def listen(self) -> "queue.Queue[Optional[str]]":
        stream: "queue.Queue[Optional[str]]" = queue.Queue()
        with self._streams_lock:
            self._streams.append(stream)
        return stream

    def forget(self, stream: "queue.Queue[Optional[str]]") -> None:
        with self._streams_lock:
            if stream in self._streams:
                self._streams.remove(stream)


class _Handler(BaseHTTPRequestHandler):
    server: CaixaServer
    protocol_version = "HTTP/1.1"
    server_version = "Caixa"
    sys_version = ""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 (the base class's name)
        return  # requests are not logged: their addresses name people's pages

    # --- Answers ----------------------------------------------------------------------------

    def _headers(
        self, status: int, kind: Optional[str], length: Optional[int], extra: dict[str, str]
    ) -> None:
        self.send_response(status)
        if kind is not None:
            self.send_header("Content-Type", kind)
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.send_header("X-Content-Type-Options", "nosniff")
        cache_control = extra.get("Cache-Control", "no-store")
        self.send_header("Cache-Control", cache_control)
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in extra.items():
            if name.lower() == "cache-control":
                continue
            self.send_header(name, value)
        self.end_headers()

    @staticmethod
    def _mime_compressible(mime: str) -> bool:
        base = mime.split(";")[0].strip().lower()
        return base.startswith("text/") or base in {
            "application/javascript",
            "application/json",
            "application/xml",
            "image/svg+xml",
        }

    def _accepts_gzip(self) -> bool:
        header = self.headers.get("Accept-Encoding") or ""
        for part in header.split(","):
            tokens = [item.strip().lower() for item in part.split(";")]
            if tokens[0] == "gzip" and not any(t.replace(" ", "") == "q=0" for t in tokens[1:]):
                return True
        return False

    def _etag_matches(self, etag: str) -> bool:
        header = self.headers.get("If-None-Match")
        if not header:
            return False
        stripped = header.strip()
        if stripped == "*":
            return True
        target = etag.removeprefix("W/")
        return any(
            candidate.strip().removeprefix("W/") == target for candidate in header.split(",")
        )

    def _send_304(self, etag: str, extra: dict[str, str]) -> None:
        kept = {
            name: value
            for name, value in extra.items()
            if name.lower() in {"cache-control", "content-security-policy", "vary", "set-cookie"}
        }
        kept.setdefault("Cache-Control", "no-cache")
        kept["ETag"] = etag
        self._headers(304, None, None, kept)

    def _send_static(self, file: Path, kind: str, extra: dict[str, str]) -> None:
        st = file.stat()
        etag = f'W/"{st.st_size}-{st.st_mtime_ns}"'
        compressible = self._mime_compressible(kind)
        headers = {"Cache-Control": "no-cache", "ETag": etag, **extra}
        if compressible:
            headers["Vary"] = "Accept-Encoding"
        if self._etag_matches(etag):
            return self._send_304(etag, headers)
        body = file.read_bytes()
        if compressible and len(body) >= GZIP_MIN_BYTES and self._accepts_gzip():
            body = gzip.compress(body, compresslevel=5)
            headers["Content-Encoding"] = "gzip"
        self._send(200, body, kind, headers)

    def _send(
        self, status: int, body: bytes, kind: str, extra: Optional[dict[str, str]] = None
    ) -> None:
        self._headers(status, kind, len(body), extra or {})
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, body: Any, status: int = 200) -> None:
        data = json.dumps(body, ensure_ascii=False, default=str, separators=(",", ":")).encode(
            "utf-8"
        )
        self._send(status, data, "application/json; charset=utf-8")

    def _text(self, status: int, text: str) -> None:
        self._send(status, text.encode("utf-8"), "text/plain; charset=utf-8",
                   {"Content-Security-Policy": "default-src 'none'"})  # fmt: skip

    def _page(self, status: int, title: str, text: str) -> None:
        html = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Caixa</title>"
            "<style>body{font:16px/1.5 system-ui,sans-serif;background:#eceff4;color:#2e3440;"
            "max-width:36rem;margin:4rem auto;padding:0 1rem}h1{font-size:1.4rem}</style></head>"
            f"<body><h1>{title}</h1><p>{text}</p></body></html>"
        )
        self._send(status, html.encode("utf-8"), "text/html; charset=utf-8",
                   {"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"})  # fmt: skip

    # --- Who is asking ----------------------------------------------------------------------

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        return host in {f"127.0.0.1:{self.server.port}", f"localhost:{self.server.port}"}

    def _from_elsewhere(self) -> bool:
        """A page of another site asked (a browser says so in `Sec-Fetch-Site`; typing the address
        or opening a bookmark says `none`): such a page must not read what Caixa holds."""
        return (self.headers.get("Sec-Fetch-Site") or "same-origin").lower() not in {"same-origin", "none"}

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is None:
            return True  # not a browser's cross-site request (those always say where from)
        return origin.lower() in {
            f"http://127.0.0.1:{self.server.port}",
            f"http://localhost:{self.server.port}",
        }

    def _admitted(self) -> bool:
        if not self._host_ok():
            self._text(HTTPStatus.MISDIRECTED_REQUEST, "This address is not Caixa's.")
            return False
        if self._from_elsewhere():
            self._text(HTTPStatus.FORBIDDEN, "Caixa does not answer another site.")
            return False
        return True

    # --- GET, HEAD, POST --------------------------------------------------------------------

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if not self._admitted():
            return
        if url.path in ("/", "/index.html") or url.path in MAIL_WINDOWS:
            return self._send_static(
                APP / "index.html", "text/html; charset=utf-8", {"Content-Security-Policy": APP_CSP}
            )
        if url.path.startswith("/app/") and url.path[5:] in APP_FILES:
            name = url.path[5:]
            kind = APP_FILES[name] + "; charset=utf-8"
            return self._send_static(APP / name, kind, {"Content-Security-Policy": APP_CSP})
        if url.path == "/api/caixa/status":
            return self._json({"worker": "running", "shell": True})
        if url.path == "/api/caixa/events":
            return self._events()
        if url.path == "/box" or url.path.startswith("/box/"):
            return self._box_file(unquote(url.path[5:]) or "index.html")
        if url.path.startswith("/library/"):
            return self._library_file(url.path[9:])
        self._text(404, "Not found.")

    def do_POST(self) -> None:
        url = urlsplit(self.path)
        # The body is read first, whatever the answer: a refusal that left it unread would spoil
        # the next request on the same connection. One too large closes the connection instead.
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            length = -1
        vault = player.asked(unquote(url.path[5:])) if url.path.startswith("/box/") else None  # of audio, or of video
        if length < 0 or length > (MAX_REQUEST if vault is None else player.LARGEST):
            self.close_connection = True
            return self._fail(400, -32600, "invalid_request", "The request is too large.")
        raw = self.rfile.read(length) if length else b""
        if not self._admitted():
            return
        changes = url.path == f"/box/{photos.CHANGES}"  # the photo gallery, about its albums
        if url.path != "/api/caixa/rpc" and not changes and vault is None:
            return self._text(404, "Not found.")
        if vault is not None and self.headers.get("Origin") is None:
            return self._text(403, "Only the vault's own page changes anything.")
        if changes and self.headers.get("Origin") is None:
            return self._text(403, "Only the gallery itself changes albums.")
        if not self._origin_ok():
            return self._text(403, "A change must come from Caixa's own window.")
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return self._fail(400, -32600, "invalid_request", "A request must be JSON.")
        if vault is not None:
            return self._answer(lambda: self.server.service.vault_change(vault.kind, vault.vault, raw))
        try:
            body = json.loads(raw or b"{}")
        except ValueError:
            return self._fail(400, -32700, "invalid_request", "The request was not valid JSON.")
        if changes:
            return self._answer(lambda: self.server.service.photos_change(body))
        method = body.get("method") if isinstance(body, dict) else None
        params = body.get("params", {}) if isinstance(body, dict) else None
        if not isinstance(method, str) or not METHOD_NAME.match(method):
            return self._fail(400, -32600, "invalid_request",
                              'A request needs a method name such as "box.status".')  # fmt: skip
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return self._fail(400, -32602, "invalid_params", "Parameters must be an object.")
        self._json(self.server.notifications.answer(method, params))

    def _answer(self, change: Callable[[], dict[str, Any]]) -> None:
        """What the photo gallery or the page of a vault asks, answered as they expect it."""
        try:
            said = change()
        except ServiceError as error:
            status = {"read_only": 403, "no_box": 404, "not_found": 404}.get(error.kind, 409)
            return self._json({"wrong": str(error)}, status)
        self._json(said["answer"], said["status"])

    def _fail(self, status: int, code: int, kind: str, message: str) -> None:
        self._json(
            {"ok": False, "error": {"code": code, "message": message, "kind": kind,
                                    "data": {"kind": kind}}},
            status,
        )  # fmt: skip

    # --- Event stream -----------------------------------------------------------------------

    def _events(self) -> None:
        stream = self.server.listen()
        try:
            self._headers(200, "text/event-stream; charset=utf-8", None,
                          {"Connection": "keep-alive", "X-Accel-Buffering": "no"})  # fmt: skip
            self.wfile.write(b'event: worker.state\ndata: {"state":"running"}\n\n')
            self.wfile.flush()
            while True:
                try:
                    text = stream.get(timeout=HEARTBEAT)
                except queue.Empty:
                    text = ": keep-alive\n\n"
                if text is None:
                    break
                self.wfile.write(text.encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self.server.forget(stream)
            self.close_connection = True

    # --- The box's files --------------------------------------------------------------------

    def _box_file(self, path: str) -> None:
        if "\0" in path:
            return self._text(400, "That is not a file of the box.")
        try:
            info = self.server.service.resolve_box_file(path)
        except ServiceError as error:
            status = {"not_found": 404, "outside_roots": 403, "no_box": 404}.get(error.kind, 400)
            return self._text(status, str(error))
        self._send_file(info)

    def _library_file(self, name: str) -> None:
        """A PDF of the library workbench, by the number the sidecar gave it, to show it over the review: only one
        the sidecar lists under the folder that was scanned (anything else is 404, whatever the reason)."""
        if not name.isdigit():
            return self._text(404, "Not found.")
        try:
            info = self.server.service.call("library.file", {"id": int(name)})
        except ServiceError:
            return self._text(404, "Not found.")
        self._send_file(info)

    def _send_file(self, info: dict[str, Any]) -> None:
        file = Path(info["absolute"])
        mime = str(
            info.get("mime") or mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        )
        size = int(info["size"])
        mtime_ns = int(info.get("mtime_ns") or file.stat().st_mtime_ns)
        policy = PDF_CSP if mime == "application/pdf" else self.server.box_policy
        extra = {"Content-Security-Policy": policy, "Accept-Ranges": "bytes",
                 "Cache-Control": "no-cache",
                 "Set-Cookie": "caixa-mode=" + ("read-only" if self.server.service.read_only else "writable")
                 + "; Path=/; SameSite=Strict"}  # (the pages read it to show no tool when read-only)  # fmt: skip
        if not INLINE.match(mime):
            extra["Content-Disposition"] = "attachment; filename*=UTF-8''" + quote(
                str(info["name"])
            )
        kind = f"{mime}; charset=utf-8" if mime.startswith("text/") else mime
        if mime == "text/html":
            gallery: "Page | PlayerPage | notes.Page | None" = self._gallery(file) or self._notes(file)
            if gallery is not None:
                return self._send_gallery(gallery, kind, extra)
            return self._box_page(file, size, mtime_ns, kind, extra)
        etag = f'W/"{size}-{mtime_ns}"'
        extra["ETag"] = etag
        compressible = self._mime_compressible(mime)
        if compressible:
            extra["Vary"] = "Accept-Encoding"
        wanted = self.headers.get("Range")
        if not wanted and self._etag_matches(etag):
            return self._send_304(etag, extra)
        chosen = parse_range(wanted, size) if wanted else None
        if chosen == "unsatisfiable":
            return self._send(416, b"", kind, {**extra, "Content-Range": f"bytes */{size}"})
        start, end = chosen if chosen else (0, max(0, size - 1))
        length = 0 if size == 0 else end - start + 1
        if chosen:
            extra["Content-Range"] = f"bytes {start}-{end}/{size}"
        elif compressible and size >= GZIP_MIN_BYTES and self._accepts_gzip():
            buf = io.BytesIO()
            with open(file, "rb") as handle, gzip.GzipFile(
                fileobj=buf, mode="wb", compresslevel=5
            ) as gz:
                for block in iter(lambda: handle.read(CHUNK), b""):
                    gz.write(block)
            extra["Content-Encoding"] = "gzip"
            return self._send(200, buf.getvalue(), kind, extra)
        self._headers(206 if chosen else 200, kind, length, extra)
        if self.command == "HEAD" or length == 0:
            return
        try:
            with open(file, "rb") as handle:
                handle.seek(start)
                left = length
                while left > 0:
                    piece = handle.read(min(CHUNK, left))
                    if not piece:
                        break
                    self.wfile.write(piece)
                    left -= len(piece)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def _gallery(self, file: Path) -> Optional["Page | PlayerPage"]:
        """The page of the photo gallery or of vaults of audio or video, when `file` is that: with where it asks for
        something to be changed, unless this is read-only."""
        service = self.server.service
        if service.box is None:
            return None
        address = f"http://{(self.headers.get('Host') or '').lower()}/box/"
        changes = None if service.read_only else f"/box/{photos.CHANGES}"
        return photos.page(service.box, file, address, changes) or service.player_page(file, address)

    def _notes(self, file: Path) -> Optional[notes.Page]:
        """The page of the notes, when `file` is that. It changes nothing, so it is the same in a box that is only read."""
        box = self.server.service.box
        return None if box is None else notes.page(box, file, f"http://{(self.headers.get('Host') or '').lower()}/")

    def _send_gallery(self, page: "Page | PlayerPage | notes.Page", kind: str, extra: dict[str, str]) -> None:
        """The gallery is qfoto's page, and those of vaults qaudio's and qvideo's, each with a policy of its own: its scripts are files of
        the library, and no other page of the box is let in more for it. So is the page of the notes, which is Caixa's own."""
        etag = f'"{hashlib.sha256(page.body).hexdigest()[:16]}"'
        extra = {**extra, "Content-Security-Policy": page.policy, "Accept-Ranges": "none", "ETag": etag}
        if self._etag_matches(etag):
            return self._send_304(etag, extra)
        self._send(200, page.body, kind, extra)

    def _box_page(
        self, file: Path, size: int, mtime_ns: int, kind: str, extra: dict[str, str]
    ) -> None:
        """A page of the box, whole (no ranges), with its scripts brought up to date (see
        `current_scripts`). Only its end is read into memory: the rest is sent as it is."""
        scripts, _, script_token = _script_bundle()
        etag = f'W/"{size}-{mtime_ns}-{script_token}"'
        extra = {**extra, "Accept-Ranges": "none", "ETag": etag, "Vary": "Accept-Encoding"}
        if self._etag_matches(etag):
            return self._send_304(etag, extra)
        cut = max(0, size - SCRIPT_TAIL)
        with open(file, "rb") as handle:
            handle.seek(cut)
            tail = handle.read()
            start = tail.find(b"<")  # never begin in the middle of a tag
            if cut and start > 0:
                cut, tail = cut + start, tail[start:]
            tail = current_scripts(tail, scripts)
            total = cut + len(tail)
            if total >= GZIP_MIN_BYTES and self._accepts_gzip():
                buf = io.BytesIO()
                with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=5) as gz:
                    handle.seek(0)
                    left = cut
                    while left > 0:
                        piece = handle.read(min(CHUNK, left))
                        if not piece:
                            break
                        gz.write(piece)
                        left -= len(piece)
                    gz.write(tail)
                extra["Content-Encoding"] = "gzip"
                return self._send(200, buf.getvalue(), kind, extra)
            self._headers(200, kind, total, extra)
            if self.command == "HEAD":
                return
            try:
                handle.seek(0)
                left = cut
                while left > 0:
                    piece = handle.read(min(CHUNK, left))
                    if not piece:
                        break
                    self.wfile.write(piece)
                    left -= len(piece)
                self.wfile.write(tail)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True
