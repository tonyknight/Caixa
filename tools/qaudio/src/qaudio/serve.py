"""`qaudio serve`: the page of a vault or a library, for a browser on this computer and no one else. There, what one
does with the recordings is kept in the vault (`changes.py`).

A page anywhere on the web can ask this computer for things, and hope for an answer. So every request is looked at
twice: whether it came to this address by its own name, and whether the player itself made it. What is given is the
page, and files that are audio by their content; never the database, the logs, or anything outside the vaults.
"""

from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import secrets
import stat
import sys
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, BinaryIO, Sequence
from urllib.parse import quote, unquote_to_bytes

from qaudio import index, library, pages
from qaudio.changes import Keeper, Sources
from qaudio.errors import Busy, QaudioError
from qaudio.sound import media
from qaudio.vault import FOLDER, Vault

ADDRESS = "127.0.0.1"
PORT = 8368  # when none is asked for: always the same, so that a bookmark goes on working (qfoto has the one before)
OPEN = ("page", "covers", "playable")  # of a vault's .qaudio; the rest of it is private
ABOVE = (("page", "app"), ("library.js",))  # of a library's
TYPES = {
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".jpg": "image/jpeg",
}
PAGES = ("", "index.html", "qaudio.html")
CHANGES = "changes"  # in a vault's .qaudio: where its page sends what is to be kept
STOP = "stop"  # in the .qaudio of what is served: where `qaudio serve --stop` asks for the end (`running.py`)
KEY = "Qaudio-Key"
LARGEST = 1 << 25  # bytes of such a request: a playlist of hundreds of thousands


class Server(ThreadingHTTPServer):
    """Serves one vault, or the vaults of a library. `address` is where; `serve_forever` works until `shutdown`."""

    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"  # (there it would share the port with another)
    request_queue_size = 64

    def __init__(self, root: Path | str, port: int | None = None, read_only: bool = False) -> None:
        if port is not None and port != 0 and not 1024 <= port <= 65535:
            raise QaudioError("Choose a port from 1024 to 65535, or 0 for any that is free.")
        self.read_only = read_only
        self.key: str | None = None  # whoever has it may end the service (`running.py`)
        self.troubles: list[str] = []  # vaults of a library that are left out, and why
        self.root, self.vaults = self._made_ready(Path(root))
        try:
            super().__init__((ADDRESS, PORT if port is None else port), Handler)
        except OSError as error:
            if error.errno not in (errno.EADDRINUSE, errno.EACCES):
                raise
            if port is not None:
                raise QaudioError(f"Port {port} is in use. Choose another.") from error
            super().__init__((ADDRESS, 0), Handler)
        number = self.server_address[1]
        self.address = f"http://{ADDRESS}:{number}/"
        self.names = {f"{ADDRESS}:{number}", f"localhost:{number}"}
        sources = Sources()
        self.keepers = {} if read_only else {name: Keeper(one, sources) for name, one in self.vaults.items()}  # fmt: skip

    def _made_ready(self, root: Path) -> tuple[Path, dict[str, Path]]:
        """The folder that is served, and its vaults by the names they have in addresses: "" for one that is served by itself."""
        some = [root] if Vault.exists(root) else library.vaults(root)
        if not some:
            raise QaudioError(f"There is no qaudio vault in {root}.")
        alone = some == [root] or (len(some) == 1 and not library.has_page(root))
        for one in some:
            try:
                _up_to_date(one, self.read_only)
            except QaudioError as error:
                if alone:
                    raise
                self.troubles.append(f"{one.name}: {error}")
        root = (some[0] if alone else root).resolve()
        if pages.page(root) is None:
            raise QaudioError(
                f"{root} has no page yet. Make it with: qaudio scan"
                + ("" if alone else " <one of its vaults>")
            )
        return root, {"": root} if alone else {one.name: one.resolve() for one in some}

    @property
    def is_library(self) -> bool:
        return "" not in self.vaults

    def handle_error(self, request: object, client_address: object) -> None:
        """A browser that goes away in the middle of an answer is nothing to tell of."""
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)  # type: ignore[arg-type]


def _up_to_date(root: Path, read_only: bool) -> None:
    """A vault whose page is there and, unless read-only, of this version."""
    try:
        with Vault.open(root, read_only) as vault:
            if not read_only:
                index.write(vault, ())
    except Busy:
        pass  # an import is running, and brings the page up to date itself


def marked(page: Path, changes: bool, around: bool = False) -> bytes:
    """A page, told that it is served, whether it may keep things in the vault, and whether what lies around the vaults is served too."""
    marks = f'<meta name="qaudio-served" content="{"changes" if changes else "read-only"}"{" data-around" if around else ""}>\n'
    return page.read_bytes().replace(b"</head>", marks.encode() + b"</head>", 1)


def policy(address: str, vaults: Sequence[str]) -> str:
    """The Content-Security-Policy of a page: qaudio's own scripts and styles, and files of the same address, which ends in `/`.
    `vaults`: those of a library, by name."""
    here = f"{address}{FOLDER}"
    data = [f"{address}{quote(name, safe='')}/{FOLDER}/page/data/" for name in vaults]
    scripts = " ".join([f"{here}/page/", *([f"{here}/library.js", *data] if vaults else [])])
    return (
        f"default-src 'none'; script-src {scripts}; style-src {here}/page/app/; img-src 'self'; media-src 'self';"
        " connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )


@dataclass(frozen=True)
class Page:
    """A page as it is to be sent."""

    file: str  # its name in the folder
    body: bytes
    policy: str  # its Content-Security-Policy


class Player:
    """The player for a program that has a server of its own: it gives out the files, looks at who asks, and leaves the rest to this.
    One object is for as long as the program serves, and may be asked by several threads at once. `around`: the program gives out
    what the vaults are part of too, so a link to there leads somewhere."""

    def __init__(self, read_only: bool = False, around: bool = False) -> None:
        self.read_only, self.around = read_only, around
        self.keepers: dict[Path, Keeper] = {}
        self.sources, self.lock = Sources(), threading.Lock()

    def page(self, folder: Path | str, address: str) -> Page | None:
        """The page of a vault, or the one above the vaults in a folder, served at `address`; None when there is none."""
        root = Path(folder).resolve()
        if not root.is_dir():
            return None
        alone = Vault.exists(root)
        some = [root] if alone else library.vaults(root)
        for one in some if not self.read_only else ():
            try:
                self._keeper(one.resolve()).look()
            except (QaudioError, OSError):
                pass  # (the page is as it was)
        path = pages.page(root)
        if path is None or not some:
            return None
        names = [] if alone else [one.name for one in some]
        return Page(
            path.name, marked(path, not self.read_only, self.around), policy(address, names)
        )

    def change(self, vault: Path | str, body: bytes) -> tuple[int, dict[str, Any]]:
        """Do what the page asked in the body of its request; the status and the JSON to answer with."""
        if self.read_only:
            return 403, {"wrong": "This is shown read-only."}
        root = Path(vault).resolve()
        if not Vault.exists(root):
            return 404, {"wrong": f"There is no vault {root.name} any more."}
        if len(body) > LARGEST:
            return 413, {"wrong": "This is too much at once."}
        return self._keeper(root).do(body)

    def _keeper(self, root: Path) -> Keeper:
        with self.lock:
            keeper = self.keepers.get(root)
            if keeper is None:
                _up_to_date(root, False)
                keeper = self.keepers[root] = Keeper(root, self.sources)
            return keeper


class Handler(BaseHTTPRequestHandler):
    server: Server
    protocol_version = "HTTP/1.1"
    server_version = "qaudio"
    sys_version = ""
    timeout = 120  # seconds a browser may keep a connection it does not use

    def log_message(self, format: str, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        parts = _parts(self.path.split("?")[0])
        place = self._place(parts) if parts else None
        if not self._for_us(place is not None):
            return self._refuse(403, "This is not for you.")
        if place is not None:
            return self._page(*place)
        found = self._find(parts) if parts else None
        if found is None:
            return self._refuse(404, "There is nothing here.")
        self._file(*found)

    do_HEAD = do_GET

    def do_POST(self) -> None:
        parts = _parts(self.path) or []
        if parts == [FOLDER, STOP]:
            return self._stop()
        vault = "/".join(parts[:-2])
        if parts[-2:] != [FOLDER, CHANGES] or vault not in self.server.vaults:
            return self._refuse(404, "Nothing here can be changed.")
        origin = f"http://{self.headers.get('Host', '').lower()}"
        if not self._for_us(False) or self.headers.get("Origin") != origin:
            return self._refuse(403, "Only the player itself changes anything.")
        keeper = self.server.keepers.get(vault)
        if keeper is None:
            return self._refuse(403, "This is served read-only.")
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return self._refuse(415, "This is not how the player asks.")
        length = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[0-9]{1,18}", length):
            return self._refuse(411, "It does not say how long it is.")
        if int(length) > LARGEST:
            return self._refuse(413, "This is too much at once.")
        status, said = keeper.do(self.rfile.read(int(length)))
        body = json.dumps(said, ensure_ascii=False, separators=(",", ":")).encode()
        self._send(status, body, Content_Type="application/json", Cache_Control="no-store")

    def _stop(self) -> None:
        said, key = self.headers.get(KEY, "").encode("latin-1", "replace"), self.server.key
        if not self._for_us(False) or not key or not secrets.compare_digest(said, key.encode()):
            return self._refuse(403, "Only qaudio itself stops this.")
        self.close_connection = True
        self._send(200, b"Stopped.", Content_Type="text/plain; charset=utf-8")
        threading.Thread(target=self.server.shutdown, daemon=True).start()  # (it waits for its end)

    # --- who is asking, and for what ---

    def _for_us(self, page: bool) -> bool:
        """Whether the request came by this server's own name, from its own page or from a person."""
        hosts = self.headers.get_all("Host") or []
        if len(hosts) != 1 or hosts[0].lower() not in self.server.names:
            return False
        if self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin"):
            return True
        # Someone followed a link to the player on another page. That is all another page can do.
        said = self.headers.get("Sec-Fetch-Mode"), self.headers.get("Sec-Fetch-Dest")
        return page and said == ("navigate", "document")

    def _place(self, parts: list[str]) -> tuple[Path, list[str]] | None:
        """Whose page this is an address of, and the vaults it shows beside its own."""
        *folder, name = parts
        if name not in PAGES or len(folder) > 1:
            return None
        if not folder:
            return self.server.root, sorted(self.server.vaults) if self.server.is_library else []
        root = self.server.vaults.get(folder[0]) if self.server.is_library else None
        return (root, []) if root else None

    def _find(self, parts: list[str]) -> tuple[Path, str] | None:
        """The file at this address and what it is; None when there is none, or it is not to be given.

        The path is looked at as it was asked for, and again as the disk has it: a link, or a disk that takes several
        spellings for one name, must not lead to what is private.
        """
        server, root = self.server, self.server.root
        above = server.is_library and parts[0] == FOLDER
        if server.is_library and not above:
            if parts[0] not in server.vaults:
                return None
            root, parts = server.vaults[parts[0]], parts[1:]
        if not _public(parts, above):
            return None
        try:
            path = root.joinpath(*parts).resolve(strict=True)
            there = path.relative_to(root).parts
            if not _public(there, above) or not stat.S_ISREG(path.stat().st_mode):
                return None
            kind = TYPES.get(path.suffix.lower()) if there[0] == FOLDER else None
            kind = kind or (None if above else media(path))
        except (OSError, ValueError, RuntimeError):  # (a link to itself is one of the last two)
            return None
        return (path, kind) if kind else None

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

    def _page(self, root: Path, vaults: list[str]) -> None:
        path = pages.page(root)
        if path is None:
            return self._refuse(404, "The page is gone. Make it again with: qaudio scan")
        for name, one in self.server.vaults.items():
            if name in self.server.keepers and (one == root or vaults):
                self.server.keepers[name].look()
        body = marked(path, not self.server.read_only)
        mark = f'"{hashlib.sha256(body).hexdigest()[:16]}"'
        if self._has(mark):
            return self._begin(304, ETag=mark, Cache_Control="no-cache")
        address = f"http://{self.headers['Host'].lower()}/"
        if self.server.is_library and not vaults:  # one of its vaults, by itself
            address += quote(next(name for name, one in self.server.vaults.items() if one == root), safe="") + "/"  # fmt: skip
        about = {
            "Content_Security_Policy": policy(address, vaults),
            "Cross_Origin_Opener_Policy": "same-origin",
        }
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


def _parts(asked: str) -> list[str] | None:
    """The names an address is made of; None for one that no page of ours has."""
    if not asked.startswith("/"):
        return None
    try:
        parts = [unquote_to_bytes(part).decode("utf-8") for part in asked.split("/")[1:]]
    except UnicodeDecodeError:
        return None
    apart = {"/", "\0", os.sep, os.altsep or "/"} | ({":"} if os.name == "nt" else set())
    return None if any(set(part) & apart for part in parts) else parts


def _public(parts: Sequence[str], above: bool) -> bool:
    """Whether what is at this place in a vault, or `above` some vaults, is for a page at all."""
    parts = tuple(parts)
    if parts[:1] == (FOLDER,):
        parts = parts[1:]
        if above and not any(parts[: len(one)] == one for one in ABOVE):
            return False
        if not above and (len(parts) < 2 or parts[0] not in OPEN):
            return False
    elif above:
        return False
    return bool(parts) and all(part and not part.startswith(".") for part in parts)


def _part(asked: str, size: int) -> tuple[int, int] | tuple[()] | None:
    """The first and last byte asked for; () when the file has none of them; None for all of it, also when several parts
    are asked for at once, which no player does."""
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
