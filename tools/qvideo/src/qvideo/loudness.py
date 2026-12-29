"""How loud each video is, so that all can be played at an even volume (D27). Only where the purpose wants it: home videos are played as they are.

Loudness after EBU R 128, as FFmpeg measures it.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from qvideo import ffmpeg
from qvideo.afterwards import Report, go_through
from qvideo.database import now
from qvideo.parallel import Gone, Workers
from qvideo.reading import Cancelled, Progress, never
from qvideo.vault import Vault

SILENCE = -70.0  # LUFS: what is not louder is silence
LOUD = re.compile(rb"\bI:\s*(-?[\d.]+) LUFS")
PEAK = re.compile(rb"\bPeak:\s*(-?[\d.]+) dBFS")

Heard = tuple[float | None, float | None]  # in LUFS, and the loudest sample in dBFS


def listen(path: Path) -> Heard:
    """Hear a video from its beginning to its end. Nothing for silence, and for what cannot be heard."""
    ran = subprocess.run(
        [ffmpeg.needed(), "-hide_banner", "-nostats", "-nostdin", "-threads", "1", "-vn", "-sn", "-dn", "-i", f"file:{path}", "-map", "0:a:0",
         "-af", "ebur128=peak=sample:framelog=quiet", "-f", "null", "-"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True, check=False,
    )  # fmt: skip
    loud, peak = LOUD.findall(ran.stderr), PEAK.findall(ran.stderr)
    if not loud or float(loud[-1]) <= SILENCE:
        return None, None
    return float(loud[-1]), float(peak[-1]) if peak else None


def waiting(vault: Vault) -> list[tuple[int, Path]]:
    """The videos to hear: those with a sound that were not heard yet."""
    if not vault.purpose.play["even_volume"]:
        return []
    return [(number, vault.root / path) for number, path in vault.database.execute(
        "SELECT video_id, file_path FROM cx_video WHERE loudness_measured_at IS NULL AND missing_since IS NULL AND sound_kind IS NOT NULL"
        " ORDER BY video_id")]  # fmt: skip


def keep(
    vault: Vault,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Report:
    """Measure what is not measured. Stopped, the next time goes on with the rest."""

    def work(pool: Workers, one: tuple[int, Path]) -> Heard:
        try:
            return pool.do(listen, one[1])
        except (Gone, OSError):
            return None, None

    def write(one: tuple[int, Path], heard: Heard) -> int:
        vault.database.execute(
            "UPDATE cx_video SET loudness_lufs = ?, loudest_peak_dbfs = ?, loudness_measured_at = ? WHERE video_id = ?",
            (*heard, now(), one[0]),
        )
        return one[0]

    return go_through(vault, waiting(vault), work, write, what="measuring", workers=workers, progress=progress, cancelled=cancelled)  # fmt: skip
