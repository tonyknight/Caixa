"""The photo library's own upkeep, from Settings (Phase1-QfotoIntegration, D8): scan the photos after
changes made in another program, rebuild the photo database, and update the maps. qfoto does each, and
a job of Caixa's runs it, with its progress and a way to stop it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, Optional

from caixa import photos, requirements, settings
from caixa.box import Box
from caixa.collectors.base import Progress
from caixa.collectors.photos import NAMED, Steps, qfoto_errors, update_maps

if TYPE_CHECKING:
    from qfoto.commands import Report

#: The jobs, by the name of each.
JOBS = ("photos-scan", "photos-rebuild", "photos-maps")


def held(box: Box) -> Optional[dict[str, Any]]:
    """What the window is to know: None for a box without photos, and else how many it has (None when
    they cannot be counted, as when their database is broken: then it can be rebuilt)."""
    from caixa.photos.pages import about
    from caixa.photos.videos import begun

    if not photos.there(box):
        return None
    known = about(box)
    return {
        "count": known.photos + known.videos if known else None,
        "videos": known.videos if known else 0,  # that can go to the home videos
        "moving": begun(box),  # (that was stopped, and goes on)
    }


def run(box: Box, job: str, progress: Callable[[Progress], None]) -> dict[str, Any]:
    """Do one of `JOBS`, and say what came of it."""
    requirements.check("look after the photos", ["qfoto"])
    from qfoto import commands

    workers = int(settings.load(box)["workers"])
    done: dict[str, Any] = {"inserted": 0, "updated": 0, "unchanged": 0, "warnings": []}
    if job == "photos-maps":
        update_maps(box, workers, progress, again=True)
        return done
    steps = Steps(
        progress,
        ("scanning", "{done} of {total} photos and videos"),
        ("thumbnails", "{done} of {total} thumbnails"),
        ("faces", "Cutting out the faces: {done} of {total} photos"),
    )
    steps.say(Progress("scanning", message="Looking through the photos"))
    steps.check()
    work = commands.scan if job == "photos-scan" else commands.rebuild
    with qfoto_errors():
        report = photos.when_free(
            work, photos.root(box), workers=workers, progress=steps, cancelled=steps.stopped
        )
    steps.check()
    return {**done, **_said(report)}


def _said(report: "Report") -> dict[str, Any]:
    warnings = []
    if report.failed:
        named = "; ".join(f"{path} ({why})" for path, why in report.failed[:NAMED])
        more = f"; and {len(report.failed) - NAMED:,} more" if len(report.failed) > NAMED else ""
        many = "1 file" if len(report.failed) == 1 else f"{len(report.failed):,} files"
        warnings.append(f"{many} could not be read: {named}{more}.")
    return {
        "inserted": len(report.added),
        "updated": len(report.changed),
        "photos": {
            "added": len(report.added),
            "changed": len(report.changed),
            "moved": len(report.moved) + len(report.filed),
            "missing": len(report.missing),
            "found": len(report.found_again),
        },
        "warnings": warnings,
    }


__all__ = ["JOBS", "held", "run"]
