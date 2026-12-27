"""How loud each recording is, and each album as a whole, so that everything can be played at an even volume
(D15; Rules, section 11).

Loudness after EBU R 128 follows from blocks of 400 milliseconds, ten a second. FFmpeg says how loud each
block is; how many there are of each loudness is all that is needed for a song, and, added up, for an album.
"""

from __future__ import annotations

import math
import re
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

from qaudio import ffmpeg, index, reading
from qaudio.database import now
from qaudio.errors import QaudioError
from qaudio.parallel import Workers
from qaudio.reading import Cancelled, Progress, never
from qaudio.vault import Vault

Blocks = Mapping[int, int]  # how many there are, by their loudness in tenths
SILENCE = -700  # what is quieter than -70 LUFS does not count
GATE = 10  # nor what is so much quieter than the rest
PIECE = 2  # songs a worker takes at a time
BLOCK = re.compile(rb"M:\s*(-?[\d.]+)")
PEAK = re.compile(rb"Peak:\s*(-?[\d.]+|-inf) dBFS")


@dataclass
class Heard:
    """What was heard of one recording."""

    loudest: float | None = None  # sample, in dBFS
    blocks: dict[int, int] = field(default_factory=dict)


@dataclass
class Report:
    measured: int = 0
    stopped: bool = False
    waiting: int = 0  # for FFmpeg to be installed


def level(blocks: Blocks) -> float | None:
    """The integrated loudness, in LUFS; None for silence."""

    def mean(quietest: float) -> float | None:
        some = [(10 ** (loud / 100), count) for loud, count in blocks.items() if loud > quietest]
        many = sum(count for _power, count in some)
        return 10 * math.log10(sum(power * count for power, count in some) / many) if many else None

    whole = mean(SILENCE)
    if whole is None:
        return None
    found = mean((whole - GATE) * 10)
    return None if found is None else round(found, 1)


def listen(path: Path) -> Heard:
    """Hear a file from its beginning to its end."""
    program = ffmpeg.tool()
    if program is None:
        raise QaudioError("FFmpeg is not installed")
    asked = ["-hide_banner", "-nostats", "-nostdin", "-threads", "1", "-i", f"file:{path}", "-map", "0:a:0", "-af",
             "ebur128=peak=sample:framelog=info", "-f", "null", "-"]  # fmt: skip
    blocks: Counter[int] = Counter()
    heard = Heard()
    with subprocess.Popen([program, *asked], stderr=subprocess.PIPE) as running:
        assert running.stderr is not None
        for line in running.stderr:
            if b" TARGET:" in line and (found := BLOCK.search(line)):
                blocks[round(float(found[1]) * 10)] += 1
            elif found := PEAK.search(line):
                heard.loudest = float(found[1]) if found[1] != b"-inf" else None
    blocks.pop(-1207, None)  # (what it says before there is a whole block)
    heard.blocks = dict(blocks)
    return heard


def _listen(paths: Sequence[Path]) -> list[Heard]:
    """In a worker's process. What cannot be heard is as silence."""
    done = []
    for path in paths:
        try:
            done.append(listen(path))
        except OSError:
            done.append(Heard())
    return done


def waiting(vault: Vault) -> list[tuple[int, str, int | None]]:
    """The recordings to hear, album by album: those not heard yet, and all of an album that is not measured."""
    return vault.database.execute(
        "SELECT recording_id, file_path, release_id FROM cx_recording r LEFT JOIN cx_release a USING (release_id)"
        " WHERE missing_since IS NULL AND read_error IS NULL AND (r.loudness_measured_at IS NULL"
        " OR (release_id IS NOT NULL AND a.loudness_measured_at IS NULL)) ORDER BY release_id, recording_id"
    ).fetchall()


def keep(
    vault: Vault,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Report:
    """Measure what is not measured. Stopped, the next time goes on with the album it was at."""
    report = Report()
    wanted = waiting(vault)
    if not ffmpeg.tool():
        report.waiting, wanted = len(wanted), []
    if not wanted:
        return report
    left = Counter(release for _number, _path, release in wanted if release is not None)
    albums: dict[int, Counter[int]] = {release: Counter() for release in left}
    done = 0
    with index.keeping(vault) as changes, Workers(workers) as pool:
        pool.expect(len(wanted) * 20)  # (each takes as long as the reading of many)

        def work(
            piece: Sequence[tuple[int, str, int | None]],
        ) -> tuple[Sequence[tuple[int, str, int | None]], list[Heard]]:
            paths = [vault.root / path for _number, path, _release in piece]
            return piece, reading.one_by_one(pool, _listen, paths, lambda path: Heard())

        for piece, heard in pool.in_order(work, reading.pieces(wanted, PIECE), cancelled):
            with vault.database:
                for (number, _path, release), one in zip(piece, heard):
                    changes.recordings.add(number)
                    vault.database.execute(
                        "UPDATE cx_recording SET loudness_lufs = ?, loudest_peak_dbfs = ?, loudness_measured_at = ? WHERE recording_id = ?",
                        (level(one.blocks), one.loudest, now(), number),
                    )
                    if release is None:
                        continue
                    albums[release].update(one.blocks)
                    left[release] -= 1
                    if not left[release]:
                        vault.database.execute(
                            "UPDATE cx_release SET loudness_lufs = ?, loudness_measured_at = ? WHERE release_id = ?",
                            (level(albums.pop(release)), now(), release),
                        )
            done += len(piece)
            if progress is not None:
                progress("measuring", len(wanted), done, piece[-1][1])
    report.measured, report.stopped = done, done < len(wanted)
    return report
