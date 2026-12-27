"""Undo of an import of audio (Istanbul/Phase1-QaudioIntegration, D13): what `Audio/` had before, what came, and taking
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

from caixa import audio, requirements
from caixa.audio.names import listed, when_free

if TYPE_CHECKING:
    from caixa.box import Box

BEFORE, CAME, OUT = "before.json", "came.json", "out"
#: What a person did, by qaudio's name for it.
DID = {
    "plays": "listened",
    "stars": "gave stars",
    "playlists": "changed playlists",
    "names": "said who is who",
    "notes": "wrote notes",
}


def keep(box: "Box", folder: Path) -> None:
    """Before an import of audio: note what is there."""
    if requirements.missing(["qaudio"]):
        return  # (the import says so, and stops there)
    readme = box.root / "README.md"
    spoken = readme.is_file() and audio.README in readme.read_text(encoding="utf-8")
    folder.mkdir(parents=True, exist_ok=True)
    vaults = {one["id"]: one for one in map(_note, audio.vaults(box))}
    _write(folder / BEFORE, {"readme": spoken, "vaults": vaults, "begun": _begun(box)})


def came_in(box: "Box", folder: Path) -> None:
    """After it, however it ended: note which vaults and which files it brought."""
    from qaudio import commands

    before = _read(folder / BEFORE).get("vaults")
    if before is None:
        return
    new, added = [], []
    begun = _read(folder / BEFORE).get(
        "begun", []
    )  # (what an earlier import left goes with that one)
    for one in _ours(box):
        if one.name in begun and not audio.is_vault(one):
            continue
        now = _note(one)
        there = before.get(now["id"]) if now["id"] else None
        if there is None:
            new.append(now)
        elif files := sorted(set(now["files"]) - set(there["files"])):
            imports = [number for number in now["imports"] if number not in there["imports"]]
            added.append({**now, "files": files, "imports": imports})
    for note in (*new, *added):
        note["did"] = commands.by_person(audio.root(box) / note["name"]) if note["id"] else {}
    _write(folder / CAME, {"new": new, "added": added})


def since(box: "Box", folder: Path) -> list[str]:
    """What a person did in those vaults since the import, and what becomes of it, in sentences."""
    from qaudio import commands

    came, said = _read(folder / CAME), []
    for goes, notes in ((True, came.get("new", [])), (False, came.get("added", []))):
        for note in notes:
            vault = _find(box, note)
            if vault is None or not note["did"]:
                continue
            now = commands.by_person(vault)
            did = [words for what, words in DID.items() if now.get(what) != note["did"].get(what)]
            if did:
                said.append(
                    f"Someone {listed(did)} in {vault.name} since this import. "
                    + (
                        "That goes with it."
                        if goes
                        else "What concerns the other recordings stays."
                    )
                )
    return said


def put_back(
    box: "Box",
    folder: Path,
    workers: int,
    progress: Optional[Callable[[int, int, str], None]] = None,
) -> int:
    """`Audio/` as it was before the import. Says how many files were taken out."""
    from qaudio import commands

    came, removed = _read(folder / CAME), 0
    if not came:
        return 0
    for note in came["new"]:
        vault = _find(box, note)
        if vault is not None:
            done = when_free(commands.remove_vault, vault, note["files"], note["imports"])
            _refuse(done.failed)
            removed += done.files
    for note in came["added"]:
        vault = _find(box, note)
        if vault is not None:
            removed += _take_out(vault, note, folder / OUT, workers, progress)
    audio.settle(box)
    if not audio.there(box) and not _read(folder / BEFORE).get("readme"):
        audio.untell_readme(box)
    return removed


def _take_out(
    vault: Path,
    note: dict[str, Any],
    out: Path,
    workers: int,
    progress: Optional[Callable[[int, int, str], None]],
) -> int:
    """What an import added to a vault: its recordings, and the pictures and playlists that came beside them."""
    from qaudio import commands

    def tell(_what: str, total: int, done: int, name: str) -> None:
        if progress is not None:
            progress(done, total, name)

    removed, held = 0, {one.number for one in when_free(commands.imports, vault)}
    try:
        for number in note["imports"]:
            if number in held:
                report = when_free(
                    commands.take_back, vault, number, out, workers=workers, progress=tell
                )
                _refuse(report.failed)
                removed += len(report.taken)
    finally:
        shutil.rmtree(out, ignore_errors=True)
    known = {
        one.path for one in commands.recordings(vault)
    }  # (one that is here by another import by now)
    beside = [one for one in note["files"] if one not in known and (vault / one).is_file()]
    for one in beside:
        (vault / one).unlink()
        _tidy((vault / one).parent, vault)
    if beside:
        when_free(commands.scan, vault, workers=workers)
    return removed + len(beside)


def _refuse(failed: list[tuple[str, str]]) -> None:
    if failed:
        name, why = failed[0]
        more = f", and {len(failed) - 1:,} more" if len(failed) > 1 else ""
        raise OSError(
            f"{name} could not be taken out ({why}){more}. Undo the import again once that is put right."
        )


def _ours(box: "Box") -> list[Path]:
    """The vaults, and the beginnings of one whose import was stopped."""
    try:
        there = sorted(audio.root(box).iterdir())
    except OSError:
        return []
    return [one for one in there if not one.name.startswith(".") and (one / audio.OWN).is_dir()]


def _begun(box: "Box") -> list[str]:
    return [one.name for one in _ours(box) if not audio.is_vault(one)]


def _note(vault: Path) -> dict[str, Any]:
    from qaudio import commands

    number, imports = "", []
    if audio.is_vault(vault):
        number, imports = commands.about(vault).id, [one.number for one in commands.imports(vault)]
    return {"id": number, "name": vault.name, "imports": imports, "files": _files(vault)}


def _find(box: "Box", note: dict[str, Any]) -> Optional[Path]:
    """The vault of a note, also when its folder has another name by now."""
    from qaudio import commands

    if not note["id"]:
        place = audio.root(box) / note["name"]
        return place if (place / audio.OWN).is_dir() and not audio.is_vault(place) else None
    return next((one for one in audio.vaults(box) if commands.about(one).id == note["id"]), None)


def _files(vault: Path) -> list[str]:
    """The files that a person sees in a vault."""
    found = []
    for folder, names, files in os.walk(vault):
        if Path(folder) == vault:
            names[:] = [one for one in names if one != audio.OWN]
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


__all__ = ["came_in", "keep", "put_back", "since"]
