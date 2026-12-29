"""Undo of an import of vaults (Istanbul/Phase1-QaudioIntegration, D13): what the folder had before, what came, and taking
exactly that out again.

A vault that came goes as a whole, but for a file that somebody put into it since. From a vault that was there before, only
what the import brought goes. The stars, plays and playlists of a vault are in the vault, so what a person did since goes
with a vault that goes: `since` says so first.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Optional

from caixa.vaults import Vaults
from caixa.vaults.names import listed

if TYPE_CHECKING:
    from caixa.box import Box

BEFORE, CAME, OUT = "before.json", "came.json", "out"


def keep(kind: Vaults, box: "Box", folder: Path) -> None:
    """Before an import: note what is there."""
    if not kind.installed:
        return  # (the import says so, and stops there)
    readme = box.root / "README.md"
    spoken = readme.is_file() and kind.readme in readme.read_text(encoding="utf-8")
    folder.mkdir(parents=True, exist_ok=True)
    vaults = {one["id"]: one for one in (_note(kind, one) for one in kind.vaults(box))}
    _write(folder / BEFORE, {"readme": spoken, "vaults": vaults, "begun": _begun(kind, box)})


def came_in(kind: Vaults, box: "Box", folder: Path) -> None:
    """After it, however it ended: note which vaults and which files it brought."""
    before = _read(folder / BEFORE).get("vaults")
    if before is None:
        return
    new, added = [], []
    begun = _read(folder / BEFORE).get(
        "begun", []
    )  # (what an earlier import left goes with that one)
    for one in _ours(kind, box):
        if one.name in begun and not kind.is_vault(one):
            continue
        now = _note(kind, one)
        there = before.get(now["id"]) if now["id"] else None
        if there is None:
            new.append(now)
        elif files := sorted(set(now["files"]) - set(there["files"])):
            imports = [number for number in now["imports"] if number not in there["imports"]]
            added.append({**now, "files": files, "imports": imports})
    for note in (*new, *added):
        note["did"] = kind.commands.by_person(kind.root(box) / note["name"]) if note["id"] else {}
    _write(folder / CAME, {"new": new, "added": added})


def since(kind: Vaults, box: "Box", folder: Path) -> list[str]:
    """What a person did in those vaults since the import, and what becomes of it, in sentences."""
    came, said = _read(folder / CAME), []
    for goes, notes in ((True, came.get("new", [])), (False, came.get("added", []))):
        for note in notes:
            vault = _find(kind, box, note)
            if vault is None or not note["did"]:
                continue
            now = kind.commands.by_person(vault)
            did = [
                words for what, words in kind.did.items() if now.get(what) != note["did"].get(what)
            ]
            goes = goes and not _more(kind, vault, note)
            if did:
                said.append(
                    f"Someone {listed(did)} in {vault.name} since this import. "
                    + (
                        "That goes with it."
                        if goes
                        else f"What concerns the other {kind.item}s stays."
                    )
                )
    return said


def not_by_a_person(
    kind: Vaults, folder: Path, vault: Path, before: dict[str, str], after: dict[str, str]
) -> None:
    """Caixa wrote something into a vault: its marks, which were `before`, are `after` now. What was noted of it follows."""
    came = _read(folder / CAME)
    notes = [note for some in came.values() for note in some if note["id"] and note["did"]]
    number = kind.commands.about(vault).id if notes else None
    changed = False
    for note in notes:
        for what, mark in after.items() if note["id"] == number else ():
            if before.get(what) != mark and note["did"].get(what) == before.get(what):
                note["did"][what], changed = mark, True
    if changed:
        _write(folder / CAME, came)


def put_back(
    kind: Vaults,
    box: "Box",
    folder: Path,
    workers: int,
    progress: Optional[Callable[[int, int, str], None]] = None,
) -> int:
    """The folder as it was before the import. Says how many files were taken out."""
    came, removed = _read(folder / CAME), 0
    if not came:
        return 0
    for note in came["new"]:
        vault = _find(kind, box, note)
        if vault is not None and _more(kind, vault, note):
            removed += _take_out(kind, vault, note, folder / OUT, workers, progress)
        elif vault is not None:
            done = kind.when_free(kind.commands.remove_vault, vault, note["files"], note["imports"])
            _refuse(done.failed)
            removed += done.files
    for note in came["added"]:
        vault = _find(kind, box, note)
        if vault is not None:
            removed += _take_out(kind, vault, note, folder / OUT, workers, progress)
    kind.settle(box)
    if not kind.there(box) and not _read(folder / BEFORE).get("readme"):
        kind.untell_readme(box)
    return removed


def _more(kind: Vaults, vault: Path, note: dict[str, Any]) -> bool:
    """Whether files of others came into a vault that this import brought, which no undo is about: the videos of the photo library
    (`caixa.photos.videos`). Then the vault stays, and only what the import brought goes."""
    return bool(note["id"]) and any(
        one.how == "move" and one.number not in note["imports"]
        for one in kind.commands.imports(vault)
    )


def _take_out(
    kind: Vaults,
    vault: Path,
    note: dict[str, Any],
    out: Path,
    workers: int,
    progress: Optional[Callable[[int, int, str], None]],
) -> int:
    """What an import added to a vault: what it says it brought, and the pictures and playlists that came beside."""

    def tell(_what: str, total: int, done: int, name: str) -> None:
        if progress is not None:
            progress(done, total, name)

    removed, held = 0, {one.number for one in kind.when_free(kind.commands.imports, vault)}
    try:
        for number in note["imports"]:
            if number in held:
                report = kind.when_free(
                    kind.commands.take_back, vault, number, out, workers=workers, progress=tell
                )
                _refuse(report.failed)
                removed += len(report.taken)
    finally:
        shutil.rmtree(out, ignore_errors=True)
    known = {
        one.path for one in getattr(kind.commands, f"{kind.item}s")(vault)
    }  # (one that is here by another import by now)
    beside = [one for one in note["files"] if one not in known and (vault / one).is_file()]
    for one in beside:
        (vault / one).unlink()
        _tidy((vault / one).parent, vault)
    if beside:
        kind.when_free(kind.commands.scan, vault, workers=workers)
    return removed + len(beside)


def _refuse(failed: list[tuple[str, str]]) -> None:
    if failed:
        name, why = failed[0]
        more = f", and {len(failed) - 1:,} more" if len(failed) > 1 else ""
        raise OSError(
            f"{name} could not be taken out ({why}){more}. Undo the import again once that is put right."
        )


def _ours(kind: Vaults, box: "Box") -> list[Path]:
    """The vaults, and the beginnings of one whose import was stopped."""
    try:
        there = sorted(kind.root(box).iterdir())
    except OSError:
        return []
    return [one for one in there if not one.name.startswith(".") and (one / kind.own).is_dir()]


def _begun(kind: Vaults, box: "Box") -> list[str]:
    return [one.name for one in _ours(kind, box) if not kind.is_vault(one)]


def _note(kind: Vaults, vault: Path) -> dict[str, Any]:
    number, imports = "", []
    if kind.is_vault(vault):
        number, imports = kind.commands.about(vault).id, [
            one.number for one in kind.commands.imports(vault)
        ]
    return {"id": number, "name": vault.name, "imports": imports, "files": _files(kind, vault)}


def _find(kind: Vaults, box: "Box", note: dict[str, Any]) -> Optional[Path]:
    """The vault of a note, also when its folder has another name by now."""
    if not note["id"]:
        place = kind.root(box) / note["name"]
        return place if (place / kind.own).is_dir() and not kind.is_vault(place) else None
    return next(
        (one for one in kind.vaults(box) if kind.commands.about(one).id == note["id"]), None
    )


def _files(kind: Vaults, vault: Path) -> list[str]:
    """The files that a person sees in a vault."""
    found = []
    for folder, names, files in os.walk(vault):
        if Path(folder) == vault:
            names[:] = [one for one in names if one != kind.own]
        found += [
            (Path(folder) / one).relative_to(vault).as_posix()
            for one in files
            if one != ".DS_Store"
        ]
    return sorted(found)


def _tidy(folder: Path, stop: Path) -> None:
    while folder != stop and all(one.name == ".DS_Store" for one in folder.iterdir()):
        shutil.rmtree(folder)
        folder = folder.parent


def _read(file: Path) -> dict[str, Any]:
    try:
        said = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return said if isinstance(said, dict) else {}


def _write(file: Path, said: dict[str, Any]) -> None:
    file.write_text(json.dumps(said, ensure_ascii=False), encoding="utf-8")


__all__ = ["came_in", "keep", "not_by_a_person", "put_back", "since"]
