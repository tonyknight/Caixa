"""The vaults of one kind in Caixa's window, and looking after them from Settings (Phase1-QaudioIntegration, D12, D22;
Istanbul/QVideo, D39, R20): what is in each; a scan after changes made by hand or in another program; its database made
anew; and asking the sources about its artists. The tool of the vaults does the work, and a job of Caixa's runs it, with
its progress and a way to stop it.
"""

from __future__ import annotations

from typing import Any, Callable, Optional, Sequence

from caixa import requirements, settings
from caixa.box import Box
from caixa.collectors.base import Progress
from caixa.collectors.inputs import InputError
from caixa.vaults import Vaults, pages
from caixa.vaults.kinds import importer
from caixa.vaults.names import gone, plural


def jobs(kind: Vaults) -> tuple[str, str]:
    """The jobs that have the vaults to themselves, by the name of each. The vault is their option `vault`."""
    return f"{kind.key}-scan", f"{kind.key}-rebuild"


def look_up_job(kind: Vaults) -> str:
    """The one that waits for the network, beside the others."""
    return f"{kind.key}-lookup"


def held(kind: Vaults, box: Box) -> Optional[dict[str, Any]]:
    """What the window is to know: None for a box without any, and else its vaults. One that cannot be read, as when its
    database is broken, has no `count`: then it can be rebuilt. One of which nobody is ever asked about has None as `looks_up`.
    """
    vaults = []
    for vault in kind.vaults(box):
        known = pages.about(kind, vault)
        said: dict[str, Any] = {
            "name": vault.name,
            "type": None,
            "count": None,
            "holds": None,
            "size": None,
            "looks_up": False,
        }
        if known is not None:
            asked = known.looks_up if kind.asks(known) else None
            said.update(
                type=kind.kind(known), count=kind.count(known), holds=kind.holds(known), size=pages.size(known.bytes),
                missing=known.missing, looks_up=asked,
            )  # fmt: skip
        vaults.append(said)
    return {"vaults": vaults} if vaults else None


def run(
    kind: Vaults, box: Box, job: str, name: str, progress: Callable[[Progress], None]
) -> dict[str, Any]:
    """Scan the vault that is called this, or make its database anew, and say what came of it."""
    requirements.check(f"look after the {kind.things}", [kind.tool])
    vault = kind.called(box, name)
    if vault is None:
        raise gone(name)
    workers = int(settings.load(box)["workers"])
    brings = importer(kind)
    steps = brings.steps(progress)
    steps.say(Progress("reading", message=f"Looking through {vault.name}"))
    steps.check()
    work = kind.commands.scan if job == jobs(kind)[0] else kind.commands.rebuild
    try:
        with kind.errors():
            report = kind.when_free(
                work, vault, workers=workers, progress=steps.of, cancelled=steps.stopped
            )
        steps.check()
        unmade = brings.prepare(vault, workers, steps)  # (what is new, or was not done yet)
    finally:
        kind.settle(box, [vault])
    said = _said(kind, report)
    return {**said, "warnings": said["warnings"] + unmade}


def asking(kind: Vaults, message: str) -> Progress:
    """A word about looking up, while it cannot say how far it is."""
    return Progress(importer(kind).steps.SAID["looking up"][0], message=message)


def look_up(
    kind: Vaults,
    box: Box,
    name: str,
    progress: Callable[[Progress], None],
    stopped: Callable[[], bool],
) -> Optional[Any]:
    """Ask the sources about who is new in the vault that is called this, until it is done or `stopped`: what they said, or
    None without such a vault. What was found is kept, and the next time goes on from there."""
    requirements.check(f"look up {kind.asked_about}", [kind.tool])
    vault = kind.called(box, name)
    if vault is None:
        return None
    steps = importer(kind).steps(progress)
    steps.say(asking(kind, f"Asking about {vault.name}"))
    with kind.errors():
        return kind.commands.look_up(
            vault, workers=int(settings.load(box)["workers"]), progress=steps.of,
            cancelled=lambda: stopped() or steps.stopped(),
        )  # fmt: skip


def answered(kind: Vaults, asked: Sequence[Any]) -> dict[str, Any]:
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
                f"Look up again in Settings once that is put right. {kind.play_on}",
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


def _said(kind: Vaults, report: Any) -> dict[str, Any]:
    from caixa.vaults.importer import listing

    warnings = []
    if report.failed:
        many = plural(len(report.failed), "file", "files")
        warnings.append(
            f"{many} could not be read: {listing([f'{path} ({why})' for path, why in report.failed])}"
        )
    return {
        "inserted": len(report.added),
        "updated": len(report.changed),
        "unchanged": 0,
        kind.key: {
            "added": len(report.added),
            "changed": len(report.changed),
            "moved": len(report.moved) + len(report.filed),
            "missing": len(report.missing),
            "found": len(report.found_again),
        },
        "warnings": warnings,
    }


__all__ = ["answered", "asking", "held", "jobs", "look_up", "look_up_job", "run"]
