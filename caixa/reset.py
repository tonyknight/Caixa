"""Starting a box again: take out everything that was imported, keep how the box is set up.

A box being tried out is rebuilt many times. Resetting it removes:

- the pages and the files Caixa filed (photos, recordings, mail attachments, documents, notes) above
  `.caixa/`, and the box's `index.html`;
- what Caixa knows about them: the master database's items and people, each collector's working
  data, the undo snapshots, the list of imports and their logs.

It keeps:

- the box itself: its name, its folder, its `README.md`, its `Inbox/` and anything in it;
- its settings (`box.yaml`): contacts, translation, speech-to-text, privacy;
- the owner, so the box is still for the same person;
- the owner's preference file (`owner.json`, see `caixa.owner`): the names given by hand (a
  number linked to a person, a rename, a merge) and the categories people were sorted into, which
  apply again on the next import, and the list of people removed from the box, who stay out.
  Asked to forget the names, the names and categories are dropped from it; the removed list stays.

`Photos/` stays as it is: it is a photo library with a database of its own, and who is in the photos are
identities again at once (`caixa.service.box_reset`). So do `Audio/` and `Video/`, with their vaults.

Only files Caixa wrote are deleted: a file someone put in a person's folder stays, and is reported.
Nothing here touches the exports a person imported from, or Caixa's own per-user folder (where the
translation key is).
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from chattr.filing import playable_copy

from caixa import owner as owner_file
from caixa.box import Box
from caixa.obsidian import undo as notes_undo
from caixa.obsidian.git import GIT

#: The folders Caixa writes into above `.caixa/` (made again after a reset).
WRITTEN = ("People", "Groups", "Mail")
#: Folders Caixa writes into that are made when first needed (tidied, not made again).
WRITTEN_LATER = ("Documents", "Obsidian", ".data")
#: Inside `.caixa/`: what goes with the data (the settings file, box.yaml, is not among them).
STATE = (
    "work",
    "undo",
    "logs",
    "pages.json",
    "pages.fingerprints.json",
    "documents-pages.json",
    "jobs.sqlite",
    "caixa.sqlite",
)


@dataclass
class Reset:
    removed: int = 0  # files deleted above .caixa/
    left: list[str] = field(default_factory=list)  # files above .caixa/ Caixa did not write
    names_kept: int = 0  # names given by hand that were kept


def _written_files(box: Box) -> set[Path]:
    """Every file above `.caixa/` that Caixa wrote: its pages and the attachments it filed."""
    root = box.root.resolve()
    found: set[Path] = set()
    try:
        pages = json.loads((box.caixa_dir / "pages.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pages = []
    try:
        drawn = json.loads((box.caixa_dir / "documents-pages.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        drawn = []
    for relative in [
        *(pages if isinstance(pages, list) else []),
        *(drawn if isinstance(drawn, list) else []),
    ]:
        if isinstance(relative, str):
            found.add((root / relative).resolve())
    database = box.caixa_dir / "work" / "chattr" / "Database" / "chattr.sqlite"
    if database.is_file():
        with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as db:
            try:
                rows = db.execute("SELECT DISTINCT storage_path FROM attachments").fetchall()
            except sqlite3.Error:
                rows = []
        for (relative,) in rows:
            if relative:
                file = (root / relative).resolve()
                found.add(file)
                copy = playable_copy(file)  # a copy an older version made beside it
                if copy is not None:
                    found.add(copy)
    if box.master_path.is_file():  # the documents Caixa filed (their paths are in the master)
        with closing(
            sqlite3.connect(f"{box.master_path.resolve().as_uri()}?mode=ro", uri=True)
        ) as db:
            try:
                rows = db.execute(
                    "SELECT i.file_path FROM documents d JOIN items i ON i.id = d.item_id"
                ).fetchall()
            except sqlite3.Error:
                rows = []
        found |= {(root / relative).resolve() for (relative,) in rows if relative}
    found |= {file.resolve() for file in notes_undo.written(box)}
    found.add((root / "index.html").resolve())
    pieces = root / ".data"  # the index's long lists, as data beside it (Chattr's datapieces)
    if pieces.is_dir():
        found |= {piece.resolve() for piece in pieces.glob("*.js")}
    return {
        f for f in found if f.is_relative_to(root) and ".caixa" not in f.relative_to(root).parts
    }


def _keep_names(box: Box) -> str | None:
    """Write the names given by hand and the categories to the owner's preference file; returns
    the owner's name."""
    if not box.master_path.exists():
        return None
    with box.master() as master:
        owner_file.apply(box, master, force=True)
        owner_file.save(box, master)
        return next((p.name for p in master.people() if p.is_owner), None)


def _named(left: Path) -> str:
    """A repository that somebody worked in is one thing, not its thousand files."""
    parts = left.parts
    at = next((number for number, name in enumerate(parts[:-1]) if name.startswith(GIT)), None)
    return "/".join(parts if at is None else parts[: at + 1])


def reset_box(box: Box, forget_names: bool = False) -> Reset:
    """Take out everything imported into `box`; see the module text."""
    result = Reset()
    root = box.root.resolve()
    for file in sorted(_written_files(box)):
        if file.is_file() or file.is_symlink():
            file.unlink()
            result.removed += 1
    for name in (*WRITTEN, *WRITTEN_LATER):
        folder = root / name
        if not folder.is_dir():
            continue
        for left in sorted(p for p in folder.rglob("*") if p.is_file()):
            result.left.append(_named(left.relative_to(root)))
        result.left = list(dict.fromkeys(result.left))
        for inner in sorted((p for p in folder.rglob("*") if p.is_dir()), reverse=True):
            if not any(inner.iterdir()):
                inner.rmdir()
        if name in WRITTEN_LATER and not any(folder.iterdir()):
            folder.rmdir()

    owner = _keep_names(box)
    if forget_names:
        owner_file.forget_names(box)
    for part in STATE:
        state = box.caixa_dir / part
        if state.is_dir():
            shutil.rmtree(state)
        elif state.exists():
            state.unlink()
        for extra in (box.caixa_dir / f"{part}-wal", box.caixa_dir / f"{part}-shm"):
            extra.unlink(missing_ok=True)
    for sub in ("work", "logs"):
        (box.caixa_dir / sub).mkdir(parents=True, exist_ok=True)
    for folder_name in WRITTEN:
        (root / folder_name).mkdir(exist_ok=True)

    with box.master() as master:
        if owner:
            master.add_person(owner, is_owner=True)
        owner_file.apply(box, master, force=True)  # they apply again when the people return
        result.names_kept = len(owner_file.load(box)["names"])
        master.commit()
    return result
