"""A still picture from a video, with FFmpeg when it is installed."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image

from qfoto.errors import QfotoError
from qfoto.exiftool import PLACES

LONGEST = 60  # seconds to wait for a still
HOW = {"darwin": "brew install ffmpeg", "win32": "winget install Gyan.FFmpeg"}


def find() -> str | None:
    """Where FFmpeg is, or None: it is only needed for the pictures of videos."""
    return shutil.which("ffmpeg") or shutil.which("ffmpeg", path=os.pathsep.join(PLACES))


def how_to_install() -> str:
    return HOW.get(sys.platform, "sudo apt install ffmpeg")


def still(path: Path) -> Image.Image:
    """The picture one second into a video, upright; its first when it is shorter."""
    ffmpeg = find()
    if ffmpeg is None:
        raise QfotoError("FFmpeg is not installed")
    wrong = ""
    for at in ("1", "0"):
        words = [
            ffmpeg,
            "-nostdin",
            "-v",
            "error",
            "-ss",
            at,
            "-i",
            f"file:{path}",
            "-frames:v",
            "1",
        ]
        words += ["-vf", "scale=iw*sar:ih,setsar=1", "-f", "image2pipe", "-c:v", "ppm", "-"]
        try:
            ran = subprocess.run(
                words, capture_output=True, timeout=LONGEST, check=False, start_new_session=True
            )
        except subprocess.TimeoutExpired as error:
            raise QfotoError("FFmpeg took too long to make its picture") from error
        if ran.stdout:
            image: Image.Image = Image.open(BytesIO(ran.stdout))
            image.load()
            return image
        wrong = wrong or ran.stderr.decode("utf-8", "replace").strip().split("\n")[-1]
    raise QfotoError(f"FFmpeg found no picture in it: {wrong}" if wrong else "it has no picture")
