"""Reviewing and renaming in place (PDF-Maintenance R11).

A person decides about each proposal (`decide`: `accepted`, `edited` with a name they typed, `skipped`, or back to
`proposed`), or accepts every confident one (`accept_confident`). `rename` then renames each accepted or edited
file *in its own folder*, and only when it is still the file that was read:

- it is in the sidecar, under the folder that was scanned, not a link, and still there;
- its size and time are those recorded, and its SHA-256 is the one recorded when it was analysed;
- the new name is the proposal and the file's own extension; a name that is taken gets ` (2)`, ` (3)`…, and a file
  is never replaced: the new name is made with a hard link (which fails if the name exists, even one that appeared a
  moment ago) and the old one is then removed.

The sidecar follows the file (its new path and name; ready or leftover by the strict reader), the proposal is
dropped, and the old and new names are kept with the hash. `undo` puts the name back only while the file still has the
new name and that hash and nothing is at the old name; the file is then a leftover again, to be proposed for anew.
Nothing here deletes or overwrites a file.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

from caixa.box import Box
from caixa.collectors.base import Progress
from caixa.documents.organized import read_strict
from caixa.library.scan import LibraryError
from caixa.library.store import Library, _now

STATES = ("proposed", "accepted", "edited", "skipped")
#: The longest name a person may type (bytes, before the extension).
LONGEST = 200


class _Refused(Exception):
    """One file is not renamed (the message says why)."""


def _name(text: str) -> str:
    """A name a person typed, as a file name without its extension; `LibraryError` when it is not one."""
    name = " ".join((text or "").split())
    if name.lower().endswith(".pdf"):
        name = name[:-4].rstrip()
    if not name:
        raise LibraryError("A name cannot be empty.")
    if any(c in name for c in "/\\\x00") or name.startswith("."):
        raise LibraryError("A name cannot have a slash or start with a dot.")
    if len(name.encode("utf-8")) > LONGEST:
        raise LibraryError(f"A name can be at most {LONGEST} bytes.")
    return name


check_name = _name  # (the service checks a typed name before it makes a job)


def decide(box: Box, file_ids: Sequence[int], state: str, name: Optional[str] = None) -> dict[str, Any]:
    """Set the state of the proposals of these files; `edited` takes the name typed (for one file). Returns
    `changed` and the `refused` (a file with no proposal)."""
    if state not in STATES:
        raise LibraryError(f"A proposal can be {', '.join(STATES)}.")
    typed = _name(name) if name is not None else None
    if state == "edited" and (typed is None or len(file_ids) != 1):
        raise LibraryError("An edit takes a name, for one file.")
    if state != "edited" and typed is not None:
        raise LibraryError("Only an edit takes a name.")
    result: dict[str, Any] = {"changed": 0, "refused": []}
    with Library.open(box) as library:
        for file_id in file_ids:
            if not library.db.execute("SELECT 1 FROM proposals WHERE file_id = ?", (int(file_id),)).fetchone():
                result["refused"].append({"file_id": file_id, "why": "no proposal for it"})
                continue
            if typed is not None:
                library.db.execute("UPDATE proposals SET name = ?, state = 'edited' WHERE file_id = ?", (typed, int(file_id)))
            else:
                library.db.execute("UPDATE proposals SET state = ? WHERE file_id = ?", (state, int(file_id)))
            result["changed"] += 1
    return result


def accept_confident(box: Box, folder: Optional[int] = None, minimum: float = 0.9) -> int:
    """Accept every proposal still only proposed that has a date and an author and a confidence of at least
    `minimum` (in the folder, or in every one); how many."""
    chosen = 0
    with Library.open(box) as library:
        for one in library.folders():
            if folder is not None and int(one["id"]) != int(folder):
                continue
            for proposal in library.proposals(int(one["id"]), "proposed", float(minimum), limit=1_000_000):
                if proposal["missing"]:
                    continue
                library.db.execute("UPDATE proposals SET state = 'accepted' WHERE file_id = ?", (proposal["file_id"],))
                chosen += 1
    return chosen


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _move(old: Path, new: Path) -> bool:
    """Give the file at `old` the name `new`, only if nothing has that name (False when something does)."""
    try:
        os.link(old, new)
    except FileExistsError:
        return False
    except OSError:  # (a file system without hard links)
        if os.path.lexists(new):
            return False
        os.rename(old, new)
        return True
    try:
        os.unlink(old)
    except OSError:
        os.unlink(new)
        raise
    return True


def _inside(path: Path, folder: Path) -> bool:
    here = Path(os.path.realpath(path.parent))
    top = Path(os.path.realpath(folder))
    return here == top or here.is_relative_to(top)


def _check(row: Any) -> Path:
    """The file as it must still be to be renamed, or `_Refused`."""
    path = Path(row["path"])
    if path.is_symlink():
        raise _Refused("it is a link, and links are left alone")
    if not _inside(path, Path(row["folder"])):
        raise _Refused("it is outside the folder that was scanned")
    if not path.is_file():
        raise _Refused("it is no longer there")
    info = path.stat()
    if (info.st_size, info.st_mtime_ns) != (row["size"], row["mtime_ns"]):
        raise _Refused("it changed since it was read: scan and analyse it again")
    if not row["sha256"]:
        raise _Refused("it has not been read yet: analyse it first")
    if _hash(path) != row["sha256"]:
        raise _Refused("its hash is not the one recorded when it was read (the file changed)")
    return path


def _rename_one(library: Library, file_id: int) -> int:
    row = library.db.execute(
        "SELECT f.id, f.path, f.size, f.mtime_ns, f.sha256, d.path AS folder, p.name AS proposed, p.state "
        "FROM files f JOIN folders d ON d.id = f.folder_id LEFT JOIN proposals p ON p.file_id = f.id WHERE f.id = ?",
        (int(file_id),),
    ).fetchone()
    if row is None:
        raise _Refused("not in the library")
    if row["state"] not in ("accepted", "edited"):
        raise _Refused("not accepted: accept or edit its proposal first")
    path = _check(row)
    base = str(row["proposed"])
    done: Optional[Path] = None
    number = 1
    while done is None and number < 1000:
        candidate = path.with_name(base + ("" if number == 1 else f" ({number})") + path.suffix)
        number += 1
        if candidate == path:
            raise _Refused("it already has that name")
        if os.path.lexists(candidate):
            if os.path.samefile(path, candidate):  # (a case-only change on a file system that ignores case)
                os.rename(path, candidate)
                done = candidate
            continue
        if _move(path, candidate):
            done = candidate
    if done is None:
        raise _Refused("no free name was found")
    final = Path(os.path.realpath(done.parent)) / done.name
    named, why = read_strict(done.name)
    library.db.execute("DELETE FROM files WHERE path = ? AND id != ?", (str(final), int(file_id)))
    library.db.execute(
        "UPDATE files SET path = ?, name = ?, status = ?, reason = ? WHERE id = ?",
        (str(final), done.name, "ready" if named is not None else "leftover", None if named is not None else why, int(file_id)),
    )
    library.db.execute("DELETE FROM proposals WHERE file_id = ?", (int(file_id),))
    made = library.db.execute(
        "INSERT INTO renames (file_id, old_path, new_path, sha256, at) VALUES (?, ?, ?, ?, ?)",
        (int(file_id), str(path), str(final), row["sha256"], _now()),
    )
    library.db.commit()
    return int(made.lastrowid or 0)


def rename(
    box: Box, file_ids: Optional[Sequence[int]] = None, progress: Callable[[Progress], None] = lambda step: None
) -> dict[str, Any]:
    """Rename the files named, or every one accepted or edited, in place (see the module text). Returns `renamed`,
    the `renames` made (their numbers, for `undo`) and the `refused` with why."""
    result: dict[str, Any] = {"renamed": 0, "renames": [], "refused": []}
    with Library.open(box) as library:
        if file_ids is None:
            chosen = [
                int(r["file_id"])
                for r in library.db.execute(
                    "SELECT p.file_id FROM proposals p JOIN files f ON f.id = p.file_id "
                    "WHERE p.state IN ('accepted', 'edited') ORDER BY f.path"
                )
            ]
        else:
            chosen = [int(i) for i in file_ids]
        total = len(chosen)
        progress(Progress("renaming", 0, total, f"Renaming {total} PDFs"))
        for number, file_id in enumerate(chosen, start=1):
            try:
                result["renames"].append(_rename_one(library, file_id))
                result["renamed"] += 1
            except _Refused as why:
                known = library.db.execute("SELECT name FROM files WHERE id = ?", (file_id,)).fetchone()
                result["refused"].append({"file_id": file_id, "name": known["name"] if known else None, "why": str(why)})
            except OSError as error:
                result["refused"].append({"file_id": file_id, "name": None, "why": f"it could not be renamed ({error.strerror or error})"})
            progress(Progress("renaming", number, total, ""))
    return result


def listed_file(box: Box, file_id: Any) -> dict[str, Any]:
    """What the file route may serve of the file with this id (`absolute`, `name`, `size`, `mime`): only a PDF the
    sidecar lists, under the folder that was scanned, that is not a link and is still there. `LibraryError` otherwise."""
    try:
        wanted = int(file_id)
    except (TypeError, ValueError):
        raise LibraryError("That is not a file of the library.") from None
    if not Library.exists(box):
        raise LibraryError("That is not a file of the library.")
    with Library.open(box, read_only=True) as library:
        row = library.db.execute(
            "SELECT f.path, f.name, d.path AS folder FROM files f JOIN folders d ON d.id = f.folder_id WHERE f.id = ?",
            (wanted,),
        ).fetchone()
    if row is None:
        raise LibraryError("That is not a file of the library.")
    path = Path(row["path"])
    if path.suffix.lower() != ".pdf" or path.is_symlink() or not _inside(path, Path(row["folder"])) or not path.is_file():
        raise LibraryError("That is not a file of the library.")
    return {"absolute": str(path), "name": path.name, "size": path.stat().st_size, "mime": "application/pdf"}


def renames(box: Box, limit: int = 50) -> list[dict[str, Any]]:
    """The renames made, newest first (each with `id`, `old_path`, `new_path`, `sha256`, `at`, `undone_at`)."""
    if not Library.exists(box):
        return []
    with Library.open(box, read_only=True) as library:
        rows = library.db.execute(
            "SELECT id, file_id, old_path, new_path, sha256, at, undone_at FROM renames ORDER BY id DESC LIMIT ?",
            (int(limit),),
        )
        return [dict(r) for r in rows]


def undo(box: Box, rename_id: Optional[int] = None) -> dict[str, Any]:
    """Put a renamed file's name back (the latest rename not yet undone when none is named), only while the file
    still has the new name and the recorded hash and nothing is at the old name; `LibraryError` otherwise."""
    with Library.open(box) as library:
        if rename_id is None:
            row = library.db.execute("SELECT * FROM renames WHERE undone_at IS NULL ORDER BY id DESC LIMIT 1").fetchone()
            if row is None:
                raise LibraryError("There is nothing to undo.")
        else:
            row = library.db.execute("SELECT * FROM renames WHERE id = ?", (int(rename_id),)).fetchone()
            if row is None:
                raise LibraryError(f"There is no such rename ({rename_id}).")
        if row["undone_at"]:
            raise LibraryError("That rename was already undone.")
        old, new = Path(row["old_path"]), Path(row["new_path"])
        if new.is_symlink() or not new.is_file():
            raise LibraryError("The renamed file is no longer there.")
        if _hash(new) != row["sha256"]:
            raise LibraryError("The renamed file has changed since: it is left as it is.")
        if os.path.lexists(old) or not _move(new, old):
            raise LibraryError("The old name is taken by another file: it is left as it is.")
        named, why = read_strict(old.name)
        library.db.execute(
            "UPDATE files SET path = ?, name = ?, status = ?, reason = ? WHERE path = ?",
            (str(old), old.name, "ready" if named is not None else "leftover", None if named is not None else why, str(new)),
        )
        library.db.execute("UPDATE renames SET undone_at = ? WHERE id = ?", (_now(), int(row["id"])))
    return {"restored": str(old), "rename": int(row["id"])}


__all__ = ["accept_confident", "check_name", "decide", "listed_file", "rename", "renames", "undo"]
