"""Making the database again from the files, when it is lost or broken.

What the photos say is read from them again; a photo's original fingerprint, and what it was
converted from, are in the file too, or in `originals.json`; which videos are the clips of Live Photos,
likewise or in `clips.json`. Smart albums and albums come from
`albums.yaml`. The database there was stays until the new one is complete.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from qfoto import albums, index, live, originals, people
from qfoto.exiftool import find
from qfoto.library import Library
from qfoto.scan import Progress, Report, Scan, draw


def rebuild(
    root: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Report:
    """Read the whole library again. No photo is moved or changed."""
    find()
    people.read(Path(root))
    with Library.anew(root) as library:
        written = albums.load(library)
        known, clips = originals.load(library), live.load(library)
        scan = Scan(
            *(library, workers, cancelled),
            what="rebuild",
            known=known,
            clips=[clip for clip, _ in clips],
        )
        scan.run(progress)
        if scan.report.stopped:
            return scan.report  # the database there was is as it was
        live.restore(library, clips)
        scan.report.waiting = albums.restore(library, written)
        library.put_in_place()
        originals.save(library)
        live.save(library)
        with index.keeping(library) as changes:
            changes.whole = True  # every photo has a new number, so everything is written again
            draw(library, scan.report, changes.photos, workers, progress, cancelled)
    return scan.report
