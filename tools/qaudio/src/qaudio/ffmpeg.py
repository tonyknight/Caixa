"""FFmpeg, when it is installed (D5): what it says of a file. Nothing here fails without it."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path


@lru_cache
def tool(name: str = "ffmpeg") -> str | None:
    """Where `ffmpeg` or `ffprobe` is; None when it is not installed."""
    return shutil.which(name)


@dataclass
class Probed:
    codec: str
    seconds: float
    bit_rate: int | None
    sample_rate: int | None
    channels: int | None
    bit_depth: int | None
    tags: dict[str, str] = field(default_factory=dict)  # by their names in small letters


def probe(path: Path) -> Probed | None:
    """What FFmpeg says of the first sound in a file; None without FFmpeg, or when it cannot read it."""
    program = tool("ffprobe")
    if program is None:
        return None
    asked = "stream=codec_name,sample_rate,channels,bits_per_raw_sample,bits_per_sample,bit_rate,duration:stream_tags:format=duration,bit_rate:format_tags"
    ran = subprocess.run(
        [program, "-v", "error", "-select_streams", "a:0", "-show_entries", asked, "-of", "json", f"file:{path}"],
        capture_output=True, stdin=subprocess.DEVNULL,
    )  # fmt: skip
    try:
        said = json.loads(ran.stdout or b"{}")
        stream, whole = said["streams"][0], said.get("format", {})
    except (ValueError, KeyError, IndexError):
        return None

    def number(*values: object) -> int | None:
        return next((int(str(one)) for one in values if str(one).isdigit() and int(str(one))), None)

    tags = {**stream.get("tags", {}), **whole.get("tags", {})}
    return Probed(
        stream.get("codec_name", "other"), float(whole.get("duration") or stream.get("duration") or 0),
        number(stream.get("bit_rate"), whole.get("bit_rate")), number(stream.get("sample_rate")), number(stream.get("channels")),
        number(stream.get("bits_per_raw_sample"), stream.get("bits_per_sample")), {name.lower(): str(value) for name, value in tags.items()},
    )  # fmt: skip
