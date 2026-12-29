"""FFmpeg, which says what is inside a video, and takes pictures out of it."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from functools import lru_cache

from qvideo.errors import QvideoError

# Where installers put programs, for one that was not started from a terminal.
PLACES = ("/opt/homebrew/bin", "/usr/local/bin", "/opt/local/bin", "/snap/bin")
HOW = {"darwin": "brew install ffmpeg", "win32": "winget install Gyan.FFmpeg"}


@lru_cache
def tool(name: str = "ffmpeg") -> str | None:
    """Where a program is; None when it is not installed."""
    return shutil.which(name) or shutil.which(name, path=os.pathsep.join(PLACES))


def how_to_install() -> str:
    return HOW.get(sys.platform, "sudo apt install ffmpeg")


def needed(name: str = "ffmpeg") -> str:
    """Where `ffmpeg` or `ffprobe` is; says how to install it when it is nowhere."""
    found = tool(name)
    if found is None:
        raise QvideoError(
            "qvideo needs FFmpeg to look into videos, and it is not installed."
            f"\nInstall it with:  {how_to_install()}\nor from https://ffmpeg.org, then try again."
        )
    return found


def run(
    *words: str, longest: float | None = None, name: str = "ffmpeg"
) -> subprocess.CompletedProcess[bytes]:
    """Run it, apart from the terminal, so that Ctrl-C does not reach it."""
    return subprocess.run(
        [needed(name), *words], capture_output=True, stdin=subprocess.DEVNULL, timeout=longest, start_new_session=True,
    )  # fmt: skip


def wrong(ran: subprocess.CompletedProcess[bytes]) -> str:
    """The last thing it said was wrong."""
    said = ran.stderr.decode("utf-8", "replace").strip()
    return said.rpartition("\n")[2] if said else ""
