"""The vaults in Caixa's window, and looking after them from Settings (Phase1-QaudioIntegration, D19, D22): what is in
each; a scan after changes made by hand or in another program; its database made anew; and asking the sources about its
artists and albums. qaudio does the work, and a job of Caixa's runs it, with its progress and a way to stop it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, Optional, Sequence

from caixa import audio, requirements, settings
from caixa.audio import names, pages
from caixa.audio.names import qaudio_errors, when_free
from caixa.box import Box
from caixa.collectors.base import Progress
from caixa.collectors.inputs import InputError

if TYPE_CHECKING:
    from qaudio.lookup import Report as Asked
    from qaudio.scan import Report

#: The jobs, by the name of each. The vault is their option `vault`.
JOBS = ("audio-scan", "audio-rebuild")
#: The one that waits for the network, beside the others (D12).
LOOK_UP = "audio-lookup"


def held(box: Box) -> Optional[dict[str, Any]]:
    """What the window is to know: None for a box without audio, and else its vaults. One that cannot be read, as when its
    database is broken, has no `count`: then it can be rebuilt."""
    vaults = []
    for vault in audio.vaults(box):
        known = pages.about(vault)
        said: dict[str, Any] = {
            "name": vault.name,
            "type": None,
            "count": None,
            "holds": None,
            "looks_up": False,
        }
        if known is not None:
            said.update(
                type=names.kind(known), count=known.recordings, holds=names.holds(known), missing=known.missing, looks_up=known.looks_up
            )  # fmt: skip
        vaults.append(said)
    return {"vaults": vaults} if vaults else None


def run(box: Box, job: str, name: str, progress: Callable[[Progress], None]) -> dict[str, Any]:
    """Scan the vault that is called this, or make its database anew, and say what came of it."""
    requirements.check("look after the audio", ["qaudio"])
    from qaudio import commands

    from caixa.collectors.audio import Audio, AudioSteps

    vault = names.called(box, name)
    if vault is None:
        raise names.gone(name)
    workers = int(settings.load(box)["workers"])
    steps = AudioSteps(progress)
    steps.say(Progress("reading", message=f"Looking through {vault.name}"))
    steps.check()
    work = commands.scan if job == "audio-scan" else commands.rebuild
    try:
        with qaudio_errors():
            report = when_free(
                work, vault, workers=workers, progress=steps.of, cancelled=steps.stopped
            )
        steps.check()
        unheard = Audio().prepare(vault, workers, steps)  # (what is new, or was not heard yet)
    finally:
        audio.settle(box, [vault])
    said = _said(report)
    return {**said, "warnings": said["warnings"] + unheard}


def look_up(
    box: Box, name: str, progress: Callable[[Progress], None], stopped: Callable[[], bool]
) -> Optional["Asked"]:
    """Ask the sources about who is new in the vault that is called this, until it is done or `stopped`: what they said, or
    None without such a vault. What was found is kept, and the next time goes on from there."""
    requirements.check("look up artists and albums", ["qaudio"])
    from qaudio import commands

    from caixa.collectors.audio import AudioSteps

    vault = names.called(box, name)
    if vault is None:
        return None
    steps = AudioSteps(progress)
    steps.say(Progress("looking-up", message=f"Asking about {vault.name}"))
    with qaudio_errors():
        return commands.look_up(
            vault, workers=int(settings.load(box)["workers"]), progress=steps.of,
            cancelled=lambda: stopped() or steps.stopped(),
        )  # fmt: skip


def answered(asked: Sequence["Asked"]) -> dict[str, Any]:
    """What came of looking up, when it was done in one go or in several."""
    last = asked[-1]
    many = {
        what: sum(getattr(one, what) for one in asked)
        for what in ("found", "to_check", "nobody", "together")
    }
    silent = [f"{source} did not answer: {why}." for source, why in last.troubles.items()]
    if last.waiting and silent and not any(many.values()):
        raise InputError(
            "Nobody could be looked up.",
            [
                *silent,
                "Look up again in Settings once that is put right. The audio plays as it is.",
            ],
        )
    warnings = silent
    if last.waiting:
        warnings.append(f"The next time asks again about {last.waiting:,}.")
    return {
        "inserted": 0,
        "updated": 0,
        "unchanged": 0,
        "looked_up": {**many, "waiting": last.waiting},
        "warnings": warnings,
    }


def _said(report: "Report") -> dict[str, Any]:
    from caixa.vaults.importer import listing

    warnings = []
    if report.failed:
        many = names.plural(len(report.failed), "file", "files")
        warnings.append(
            f"{many} could not be read: {listing([f'{path} ({why})' for path, why in report.failed])}"
        )
    return {
        "inserted": len(report.added),
        "updated": len(report.changed),
        "unchanged": 0,
        "audio": {
            "added": len(report.added),
            "changed": len(report.changed),
            "moved": len(report.moved) + len(report.filed),
            "missing": len(report.missing),
            "found": len(report.found_again),
        },
        "warnings": warnings,
    }


__all__ = ["JOBS", "LOOK_UP", "answered", "held", "look_up", "run"]
