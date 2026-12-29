"""Which qaudio serves what on this computer, so that `qaudio serve --stop` can end it from another window.

Each leaves a note while it serves, in a folder of the person's own: where it is, and a key. Whoever sends it that key may
end it. So no page on the web can, and no process is ended by a number that may be another's by now.
"""

from __future__ import annotations

import http.client
import json
import os
import secrets
import socket
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from qaudio import serve
from qaudio.errors import QaudioError
from qaudio.vault import FOLDER

WAIT = 10.0  # seconds one that is asked to stop has for it


def _folder() -> Path:
    if sys.platform == "darwin":
        own = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        own = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        own = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return own / "qaudio" / "running"


NOTES = _folder()


@contextmanager
def noted(server: serve.Server, asked: Path) -> Iterator[None]:
    """Leave a note of a service for as long as it runs. Where none can be written, it runs all the same. `asked`: the folder
    as the person said it, when what is served is the one vault in it."""
    server.key = secrets.token_urlsafe(32)
    note = NOTES / f"{server.server_address[1]}.json"
    said = {
        "address": server.address,
        "folder": str(server.root),
        "asked": str(asked.resolve()),
        "key": server.key,
    }
    try:
        NOTES.mkdir(parents=True, exist_ok=True)
        note.unlink(missing_ok=True)  # of one that had this port before, and crashed
        with os.fdopen(os.open(note, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
            json.dump(said, file)
    except OSError:
        pass
    try:
        yield
    finally:
        try:
            note.unlink(missing_ok=True)
        except OSError:
            pass


def notes() -> list[dict[str, Any]]:
    """What the notes say; one that cannot be read is removed."""
    said = []
    for path in sorted(NOTES.glob("*.json")):
        try:
            one = json.loads(path.read_text("utf-8"))
            said.append({"path": path, **{name: str(one[name]) for name in ("address", "folder", "asked", "key")}})  # fmt: skip
        except (ValueError, KeyError, TypeError):
            path.unlink(missing_ok=True)
        except OSError:
            pass
    return said


def stop(folder: Path | None = None) -> list[dict[str, Any]]:
    """End what this person serves: that of one `folder`, or all of it. Those that were ended."""
    ended = []
    for one in notes():
        if folder is not None and str(folder.resolve()) not in (one["folder"], one["asked"]):
            continue
        try:
            answer = ask(one["address"], one["key"])
        except TimeoutError as error:
            raise QaudioError(f"The player at {one['address']} does not answer. Press Ctrl-C in its window.") from error  # fmt: skip
        except (OSError, http.client.HTTPException):
            answer = 0
        if answer == 200:
            _wait(one["address"])
            ended.append(one)
        one["path"].unlink(missing_ok=True)  # (without an answer, it was left over)
    return ended


def ask(address: str, key: str) -> int:
    """Ask a service to stop; the status it answers with."""
    connection = http.client.HTTPConnection(address.split("/")[2], timeout=5)
    try:
        connection.request("POST", f"/{FOLDER}/{serve.STOP}", headers={serve.KEY: key.encode()})  # fmt: skip
        return connection.getresponse().status
    finally:
        connection.close()


def _wait(address: str) -> None:
    """Until its port is free, so that it can be served there again at once."""
    host, port = address.split("/")[2].split(":")
    end = time.monotonic() + WAIT
    while time.monotonic() < end:
        try:
            socket.create_connection((host, int(port)), 1).close()
        except OSError:
            return
        time.sleep(0.05)


def without_note() -> str | None:
    """The address of a player at the usual port that left no note here: of an earlier version, or someone else's."""
    connection = http.client.HTTPConnection(serve.ADDRESS, serve.PORT, timeout=2)
    try:
        connection.request("HEAD", "/")
        if (connection.getresponse().getheader("Server") or "").startswith("qaudio"):
            return f"http://{serve.ADDRESS}:{serve.PORT}/"
    except (OSError, http.client.HTTPException):
        pass
    finally:
        connection.close()
    return None
