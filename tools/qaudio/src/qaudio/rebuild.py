"""Making the database again from the files, when it is lost or broken.

What the files say is read from them again. When each came in, and what it was before, is in
`imports.jsonl`; which names are one, in `names.yaml`; what the owner did with it, in `listening.json` and `plays/`. No file is moved or changed, and the database there
was stays until the new one is complete.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from qaudio import arrivals, bring, index, listening, m3u, playlists, scan
from qaudio.database import open_to_look
from qaudio.reading import Cancelled, Progress, never
from qaudio.vault import Vault


def rebuild(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> scan.Report:
    """Read the whole vault again."""
    with Vault.anew(root) as vault:
        bring.follow(vault)
        report = scan.anew(vault, arrivals.read(vault.folder), workers, progress, cancelled)
        if report.stopped:
            return report  # the database there was is as it was
        _still_as_loud(vault)
        listening.restore(vault)
        vault.put_in_place()
        with index.keeping(vault) as changes:
            changes.whole = True  # every recording has a new number, so everything is written again
            report.playlists = playlists.keep(vault)
            m3u.seen(vault, report.lists)
    return report


def _still_as_loud(vault: Vault) -> None:
    """How loud each is takes long to hear: what the database there was still says is taken from it."""
    songs = "SELECT sound_sha256, release_key, {} FROM cx_recording LEFT JOIN cx_release a USING (release_id)"
    try:
        with closing(open_to_look(vault.database_path)) as before:
            heard = before.execute(
                songs.format(
                    "cx_recording.loudness_measured_at, cx_recording.loudness_lufs, loudest_peak_dbfs, a.loudness_measured_at, a.loudness_lufs"
                )
            ).fetchall()
    except sqlite3.Error:
        return
    albums: dict[str, set[str]] = defaultdict(set)
    for sound, album, *_ in heard:
        albums[album].add(sound)
    now: dict[str, set[str]] = defaultdict(set)
    for sound, album in vault.database.execute(songs.format("1").replace(", 1", "")):
        now[album].add(sound)
    with vault.database:
        for sound, album, when, loud, peak, album_when, album_loud in heard:
            if when:
                vault.database.execute(
                    "UPDATE cx_recording SET loudness_measured_at = ?, loudness_lufs = ?, loudest_peak_dbfs = ? WHERE sound_sha256 = ?",
                    (when, loud, peak, sound),
                )
            if album_when and albums[album] == now[album]:
                vault.database.execute(
                    "UPDATE cx_release SET loudness_measured_at = ?, loudness_lufs = ? WHERE release_key = ?",
                    (album_when, album_loud, album),
                )
