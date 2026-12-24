"""`qfoto serve`: the library's gallery, for a browser on this computer and no one else.

A page anywhere on the web can ask this computer for things, and hope for an answer. So every request
is looked at twice: whether it came to this address by its own name, and whether the gallery itself
made it. What is given is the gallery, and files that are photos or videos by their content; never the
database, the logs, or anything outside the Master Folder.
"""

from __future__ import annotations

import errno
import hashlib
import os
import re
import stat
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import BinaryIO
from urllib.parse import unquote_to_bytes

from qfoto import index
from qfoto.errors import Busy, QfotoError
from qfoto.kinds import content_of
from qfoto.library import FOLDER, Library

ADDRESS = "127.0.0.1"
PORT = 8367  # when none is asked for: always the same, so that a bookmark goes on working
OPEN = ("gallery", "thumbs", "faces")  # of .qfoto; the rest of it is private
TYPES = {
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".jpg": "image/jpeg",
}
MEDIA = {
    "jpg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
    "avif": "image/avif",
    "heic": "image/heic",
    "tif": "image/tiff",
    "raw": "image/x-raw",
    "mov": "video/quicktime",
    "mp4": "video/mp4",
    "avi": "video/x-msvideo",
}
PAGES = ("/", "/index.html", "/qfoto.html")
AT_ONCE = 1 << 18  # bytes sent at a time, where the system does not send files itself


class Server(ThreadingHTTPServer):
    """Serves one library. `address` is where; `serve_forever` works until `shutdown`."""

    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"  # (there it would share the port with another)
    request_queue_size = 64

    def __init__(self, root: Path | str, port: int | None = None, read_only: bool = False) -> None:
        if port is not None and port != 0 and not 1024 <= port <= 65535:
            raise QfotoError("Choose a port from 1024 to 65535, or 0 for any that is free.")
        self.read_only = read_only
        self.root = _made_ready(Path(root), read_only)
        try:
            super().__init__((ADDRESS, PORT if port is None else port), Handler)
        except OSError as error:
            if error.errno not in (errno.EADDRINUSE, errno.EACCES):
                raise
            if port is not None:
                raise QfotoError(f"Port {port} is in use. Choose another.") from error
            super().__init__((ADDRESS, 0), Handler)
        number = self.server_address[1]
        self.address = f"http://{ADDRESS}:{number}/"
        self.names = {f"{ADDRESS}:{number}", f"localhost:{number}"}

    def handle_error(self, request: object, client_address: object) -> None:
        """A browser that goes away in the middle of an answer is nothing to tell of."""
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)  # type: ignore[arg-type]


def _made_ready(root: Path, read_only: bool) -> Path:
    """The library's folder, once its gallery is there and, unless read-only, of this version."""
    try:
        with Library.open(root, read_only) as library:
            if not read_only:
                index.write(library, ())
    except Busy:
        pass  # an import is running, and brings the gallery up to date itself
    root = root.resolve()
    if index.page(root) is None:
        raise QfotoError(f"{root} has no gallery yet. Make it with: qfoto scan")
    return root


class Handler(BaseHTTPRequestHandler):
    server: Server
    protocol_version = "HTTP/1.1"
    server_version = "qfoto"
    sys_version = ""
    timeout = 120  # seconds a browser may keep a connection it does not use

    def log_message(self, format: str, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        path = self.path.split("?")[0]
        if not self._for_us(path):
            return self._refuse(403, "This is not for you.")
        if path in PAGES:
            return self._page()
        found = _find(self.server.root, path)
        if found is None:
            return self._refuse(404, "There is no such photo.")
        self._file(*found)

    do_HEAD = do_GET

    # --- who is asking ---

    def _for_us(self, path: str) -> bool:
        """Whether the request came by this server's own name, from its own page or from a person."""
        hosts = self.headers.get_all("Host") or []
        if len(hosts) != 1 or hosts[0].lower() not in self.server.names:
            return False
        if self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin"):
            return True
        # Someone followed a link to the gallery on another page. That is all another page can do.
        said = self.headers.get("Sec-Fetch-Mode"), self.headers.get("Sec-Fetch-Dest")
        return path in PAGES and said == ("navigate", "document")

    # --- answers ---

    def _begin(self, status: int, **about: str) -> None:
        self.send_response(status)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in about.items():
            self.send_header(name.replace("_", "-"), value)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()

    def _refuse(self, status: int, why: str) -> None:
        if self.command not in ("GET", "HEAD"):
            self.close_connection = True  # (what it sent has not been read)
        self._send(status, why.encode(), Content_Type="text/plain; charset=utf-8")

    def _send(self, status: int, body: bytes, **about: str) -> None:
        self._begin(status, **about, Content_Length=str(len(body)))
        if self.command != "HEAD":
            self.wfile.write(body)

    def _page(self) -> None:
        path = index.page(self.server.root)
        if path is None:
            return self._refuse(404, "The gallery is gone. Make it again with: qfoto scan")
        body = path.read_bytes()
        mark = f'"{hashlib.sha256(body).hexdigest()[:16]}"'
        if self._has(mark):
            return self._begin(304, ETag=mark, Cache_Control="no-cache")
        own = f"http://{self.headers['Host'].lower()}/{FOLDER}/gallery/"
        policy = (
            f"default-src 'none'; script-src {own}; style-src {own}; img-src 'self';"
            " media-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none';"
            " frame-ancestors 'none'"
        )
        about = {"Content_Security_Policy": policy, "Cross_Origin_Opener_Policy": "same-origin"}
        html = "text/html; charset=utf-8"
        self._send(200, body, Content_Type=html, ETag=mark, Cache_Control="no-cache", **about)

    def _has(self, mark: str) -> bool:
        """Whether the browser already has what this mark is of."""
        return mark in re.split(r"\s*,\s*", self.headers.get("If-None-Match", ""))

    def _file(self, path: Path, kind: str) -> None:
        try:
            file = path.open("rb")
        except OSError:
            return self._refuse(404, "This file cannot be read.")
        with file:
            about = os.fstat(file.fileno())
            size = about.st_size
            mark = f'"{about.st_mtime_ns:x}-{size:x}"'
            said = {"ETag": mark, "Cache_Control": "no-cache", "Accept_Ranges": "bytes"}
            if self._has(mark):
                return self._begin(304, **said)
            part = None
            if self.headers.get("If-Range", mark) == mark:
                part = _part(self.headers.get("Range", ""), size)
            if part == ():
                return self._begin(416, Content_Range=f"bytes */{size}", Content_Length="0")
            first, last = part or (0, size - 1)
            if part:
                said["Content_Range"] = f"bytes {first}-{last}/{size}"
            length = last + 1 - first
            self._begin(206 if part else 200, Content_Type=kind, Content_Length=str(length), **said)
            if self.command != "HEAD" and length:
                self._pour(file, first, length)

    def _pour(self, file: BinaryIO, first: int, length: int) -> None:
        try:
            self.wfile.flush()
            sent = self.connection.sendfile(file, first, length)
        except (ConnectionError, TimeoutError):
            sent = 0
        if sent != length:
            self.close_connection = True  # the browser went away, or the file became shorter


def _part(asked: str, size: int) -> tuple[int, int] | tuple[()] | None:
    """The first and last byte asked for; () when the file has none of them; None for all of it, also
    when several parts are asked for at once, which no video player does."""
    match = re.fullmatch(r"bytes=(\d{0,18})-(\d{0,18})", asked.strip())
    if not match or match[0].endswith("=-"):
        return None
    if not match[1]:
        last = int(match[2])
        return (max(0, size - last), size - 1) if last and size else ()
    first, last = int(match[1]), int(match[2] or size - 1)
    if match[2] and last < first:
        return None
    return (first, min(last, size - 1)) if first < size else ()


def _find(root: Path, asked: str) -> tuple[Path, str] | None:
    """The file at this address and what it is; None when there is none, or it is not to be given.

    The path is looked at as it was asked for, and again as the disk has it: a link, or a disk that
    takes several spellings for one name, must not lead to what is private.
    """
    try:
        parts = [unquote_to_bytes(part).decode("utf-8") for part in asked.split("/")[1:]]
    except UnicodeDecodeError:
        return None
    apart = {"/", "\0", os.sep, os.altsep or "/"} | ({":"} if os.name == "nt" else set())
    if not asked.startswith("/") or not _public(parts) or any(set(part) & apart for part in parts):
        return None
    try:
        path = root.joinpath(*parts).resolve(strict=True)
        there = path.relative_to(root).parts
        if not _public(there) or not stat.S_ISREG(path.stat().st_mode):
            return None
        kind = TYPES.get(path.suffix.lower()) if there[0] == FOLDER else _media(path)
    except (OSError, ValueError, RuntimeError):  # (a link to itself is one of the last two)
        return None
    return (path, kind) if kind else None


def _public(parts: list[str] | tuple[str, ...]) -> bool:
    if parts[:1] in ([FOLDER], (FOLDER,)):
        if len(parts) < 3 or parts[1] not in OPEN:
            return False
        parts = parts[2:]
    return bool(parts) and all(part and not part.startswith(".") for part in parts)


def _media(path: Path) -> str | None:
    content = content_of(path)
    return MEDIA.get(content) if content else None
