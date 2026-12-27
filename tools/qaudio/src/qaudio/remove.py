"""Deleting a vault again, for a program that brought it in and takes it back: what came with it and what qaudio made for it.

Nothing else is deleted. A file that somebody put into the folder themselves stays where it is, and so does a picture they chose; then
the folder stays too, without being a vault. No command of qaudio does this: a person deletes a folder as any other.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Iterator

from qaudio import answers, naming, pages, playlists
from qaudio.errors import QaudioError
from qaudio.lock import Lock
from qaudio.lookup import found
from qaudio.vault import FOLDER, PLAYLISTS, Vault
from qaudio.whole import tidy


@dataclass
class Removed:
    """What went, and what did not. Paths are from the vault's folder."""

    files: int = 0  # outside .qaudio
    left: list[str] = field(default_factory=list)  # that somebody put there
    failed: list[tuple[str, str]] = field(default_factory=list)  # which, and why


def remove_vault(root: Path, files: Iterable[str], imports: Iterable[str] = ()) -> Removed:
    """Delete the vault in `root`, or the beginning of one: these `files`, every recording of these `imports` wherever it lies
    now, and what qaudio made for it: its page, playlists, texts, the pictures it fetched, and `.qaudio`.
    """
    root, done = root.expanduser().resolve(), Removed()
    if not (root / FOLDER).is_dir():
        raise QaudioError(f"There is no qaudio vault in {root}.")
    going = {one for one in files if _is_inside(one)}
    if Vault.exists(root):
        with Vault.open(root, read_only=True) as vault:
            going |= _brought(vault, set(imports)) | _made(vault)
    lock = Lock(root / FOLDER / "lock")
    try:
        folders = set()
        for name in sorted(going):
            file = root / name
            try:
                file.unlink()
            except FileNotFoundError:
                continue
            except OSError as error:
                done.failed.append((name, error.strerror or str(error)))
                continue
            done.files += 1
            folders.add(file.parent)
        if done.failed:  # (it is still a vault, and the same call goes on)
            return done
    finally:
        lock.release()
    shutil.rmtree(root / FOLDER)
    for folder in sorted(folders, key=lambda one: len(one.parts), reverse=True):
        tidy(folder, root.parent)
    tidy(root, root.parent)
    done.left = list(_seen(root))
    return done


def by_person(vault: Vault) -> dict[str, str]:
    """What a person did in a vault, by its kind: a mark for each, which is another one once they did more."""
    ask = vault.database.execute
    return {
        "plays": _mark(ask("SELECT sound_sha256, played_at FROM cx_play ORDER BY 1, 2").fetchall()),
        "stars": _mark(
            ask(
                "SELECT sound_sha256, stars FROM cx_listening WHERE stars IS NOT NULL ORDER BY 1"
            ).fetchall()
        ),
        "playlists": _mark(
            [
                (
                    one.relative_to(vault.root).as_posix(),
                    hashlib.sha256(one.read_bytes()).hexdigest(),
                )
                for one in playlists.files_in(vault.root / PLAYLISTS)
            ]
        ),
        "names": _mark(_text(vault.folder / answers.FILE)),
        "notes": _mark(
            ask("SELECT file_path, notes FROM cx_about WHERE notes != '' ORDER BY 1").fetchall()
        ),
    }


def _mark(said: Any) -> str:
    return hashlib.sha256(json.dumps(said, ensure_ascii=False).encode()).hexdigest()[:16]


def _text(file: Path) -> str:
    try:
        return file.read_text("utf-8")
    except OSError:
        return ""


def _is_inside(name: str) -> bool:
    at = PurePosixPath(name)
    return (
        bool(at.parts) and not at.is_absolute() and ".." not in at.parts and at.parts[0] != FOLDER
    )


def _brought(vault: Vault, imports: set[str]) -> set[str]:
    rows = vault.database.execute(
        "SELECT import_uuid, file_path FROM cx_recording JOIN cx_import USING (import_id)"
    )
    return {path for number, path in rows if number in imports}


def _made(vault: Vault) -> set[str]:
    """What qaudio wrote into the folders that people see. A picture is qaudio's own while it is the one that was fetched."""
    ask, page = vault.database.execute, pages.page(vault.root)
    fetched = set()
    for said in found.all(vault):
        for one in (said, *said.get("albums", {}).values()):
            fetched.add(one.get("written", {}).get("picture"))
    pictures = [
        *ask("SELECT file_path, picture FROM cx_portrait"),
        *ask("SELECT file_path, cover FROM cx_picture"),
    ]
    made = {path for path, mark in pictures if mark and mark in fetched}
    made |= {path for (path,) in ask("SELECT file_path FROM cx_about")}
    made |= {
        naming.as_stored(one, vault.root) for one in playlists.files_in(vault.root / PLAYLISTS)
    }
    if page:
        made.add(page.name)
    return {one for one in made if _is_inside(one)}


def _seen(root: Path) -> Iterator[str]:
    for folder, _folders, files in os.walk(root):
        for name in files:
            if name != ".DS_Store":
                yield (Path(folder) / name).relative_to(root).as_posix()
