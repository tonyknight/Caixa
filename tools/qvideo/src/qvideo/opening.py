"""Open a video of a vault in the computer's own player: what no browser plays can be watched there (Rules, section 10).

Only a file that this vault has as a video, that lies in it, and that is called and begins as one is ever opened; whoever asks says
which by its mark, never by a path.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from qvideo import film
from qvideo.errors import QvideoError
from qvideo.vault import Vault

WAIT = 3.0  # seconds in which the system says that it cannot


def play(vault: Vault, mark: str) -> None:
    """`mark`: the beginning of the video's fingerprint, 16 characters or more."""
    path = _file(vault, mark)
    if path is None:
        raise QvideoError("This video is not in the vault any more.")
    if not start(path):
        raise QvideoError(f"This computer has no player that opens {path.name}.")


def _file(vault: Vault, mark: str) -> Path | None:
    for (said,) in vault.database.execute(
        "SELECT file_path FROM cx_video WHERE film_sha256 BETWEEN ? AND ? AND missing_since IS NULL",
        (mark, mark + "g"),
    ):
        try:
            path = (vault.root / str(said)).resolve(strict=True)
            if path.is_relative_to(vault.root.resolve()) and film.media(path):
                return path
        except (OSError, RuntimeError):
            continue
    return None


def start(path: Path) -> bool:
    """Give a file to the program that the person has chosen for its kind; whether there is one."""
    if sys.platform == "win32":
        try:
            os.startfile(path)
        except OSError:
            return False
        return True
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    nothing = subprocess.DEVNULL
    try:
        ran = subprocess.Popen([opener, str(path)], stdin=nothing, stdout=nothing, stderr=nothing, start_new_session=True)  # fmt: skip
    except OSError:
        return False
    try:
        return ran.wait(WAIT) == 0
    except subprocess.TimeoutExpired:
        return True  # (some stay until the player is closed)
