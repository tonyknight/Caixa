"""Making the database again from the files, when it is lost or broken.

What the files say is read from them again. When each came in, and where it was before, is in `imports.jsonl`; which names are
one, in `names.yaml`; what the owner did with it, in `listening.json` and `plays/`. No file is moved or changed, and the
database there was stays until the new one is complete.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from qvideo import arrivals, describe, follow, index, listening, playlists, scan, stills
from qvideo.database import now, open_to_look
from qvideo.parallel import Workers
from qvideo.reading import Cancelled, Progress, never
from qvideo.source import PICTURES, ending
from qvideo.vault import MARK, Vault


def rebuild(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> scan.Report:
    """Read the whole vault again."""
    with Vault.anew(root) as vault:
        follow.follow(vault)
        report = scan.anew(vault, arrivals.read(vault.folder), workers, progress, cancelled)
        if report.stopped:
            return report  # the database there was is as it was
        _still_as_loud(vault)
        _still_there(vault)
        listening.restore(vault)
        report.playlists = playlists.keep(vault)
        with Workers(workers) as pool:
            report.texts = describe.follow(vault, pool)
        vault.put_in_place()
        with index.keeping(vault) as changes:
            changes.whole = True  # every video has a new number, so everything is written again
    return report


def _still_as_loud(vault: Vault) -> None:
    """How loud each is takes long to hear: what the database there was still says is taken from it."""
    try:
        with closing(open_to_look(vault.database_path)) as before:
            heard = before.execute(
                "SELECT loudness_measured_at, loudness_lufs, loudest_peak_dbfs, film_sha256 FROM cx_video WHERE loudness_measured_at IS NOT NULL"
            ).fetchall()
    except sqlite3.Error:
        return
    with vault.database:
        vault.database.executemany(
            "UPDATE cx_video SET loudness_measured_at = ?, loudness_lufs = ?, loudest_peak_dbfs = ? WHERE film_sha256 = ?", heard
        )  # fmt: skip


def _still_there(vault: Vault) -> None:
    """The pictures that were made of them are there still, unless one was put beside a video since."""
    found = []
    for number, film, beside in vault.database.execute(
        "SELECT video_id, film_sha256, beside FROM cx_video"
    ).fetchall():
        small, strip = (vault.stills / f"{film[:MARK]}-{size}.jpg" for size in ("s", "strip"))
        pictures = sorted((one for one in json.loads(beside) if ending(one) in PICTURES), key=lambda one: PICTURES.index(ending(one)))  # fmt: skip
        try:
            made = small.stat().st_mtime
            if any((vault.root / one).stat().st_mtime > made for one in pictures):
                continue
        except OSError:
            continue
        source = Path(pictures[0]).name if pictures else "video"
        found.append((source, stills.MANY if strip.exists() else 0, now(), number))
    with vault.database:
        vault.database.executemany(
            "UPDATE cx_video SET still = ?, strip_pictures = ?, still_made_at = ? WHERE video_id = ?",
            found,
        )
