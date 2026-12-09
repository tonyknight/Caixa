"""Scanning a folder of PDFs for the library workbench (D1, R8): which are ready for the organized import,
and why each of the others is not.

Only the *names* decide (`caixa.documents.organized.read_strict`): a name that starts with a date in brackets,
(YYYY), (YYYY-MM) or (YYYY-MM-DD), and has an author in brackets after it is `ready`; any other is a `leftover` with the
reason. The files are not opened and not hashed. A rescan looks only at what changed: a file whose size and
time are as last seen keeps its record; a new one is classified; one that vanished is forgotten (a renamed
file is one that vanished and one that came).

Links are not followed, hidden and system files are left alone, a zip is not looked into, and the box itself
is never scanned: a folder inside the box is refused, and the box is skipped when the folder holds it.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable, Iterator

from caixa.box import Box
from caixa.collectors import inputs
from caixa.collectors.base import Progress
from caixa.documents.organized import read_strict
from caixa.library.store import Library

#: How often a long scan says where it is (files).
EVERY = 200


class LibraryError(ValueError):
    """The folder cannot be scanned (the message says why)."""


def _pdfs(folder: Path, box_root: Path) -> Iterator[Path]:
    """Every `.pdf` (any case) in the folder and the folders inside it, in order."""
    for here, directories, names in os.walk(folder, followlinks=False):
        base = Path(here)
        directories[:] = sorted(
            d for d in directories
            if not d.startswith(".") and not (base / d).is_symlink() and (base / d).resolve() != box_root
        )
        for name in sorted(names):
            path = base / name
            if name.startswith(".") or path.suffix.lower() != ".pdf" or path.is_symlink() or inputs._is_system(path, folder):  # noqa: SLF001
                continue
            yield path


def check_folder(box: Box, folder: Path) -> Path:
    """The folder to scan, resolved; `LibraryError` when it is not a folder or is inside the box."""
    where = Path(folder).expanduser()
    if not where.is_dir():
        raise LibraryError(f"{where} is not a folder.")
    resolved = where.resolve()
    root = box.root.resolve()
    if resolved == root or resolved.is_relative_to(root):
        raise LibraryError(f"{where} is inside the box: the workbench is for PDFs outside it.")
    return resolved


def scan(
    box: Box, folder: Path, progress: Callable[[Progress], None] = lambda step: None
) -> dict[str, Any]:
    """Scan `folder` (see the module text); returns what was found: `seen`, `new`, `changed`,
    `unchanged`, `gone`, and how many are `ready` and `leftover`. `LibraryError` when it cannot be scanned."""
    resolved = check_folder(box, folder)
    root = box.root.resolve()
    result = {"folder": str(resolved), "seen": 0, "new": 0, "changed": 0, "unchanged": 0, "gone": 0}
    with Library.open(box) as library:
        folder_id = library.folder(str(resolved))
        known = library.known(folder_id)
        seen: set[str] = set()
        progress(Progress("scanning", 0, None, f"Looking in {resolved.name or resolved}"))
        for path in _pdfs(resolved, root):
            try:
                info = path.stat()
            except OSError:
                continue
            key = str(path)
            seen.add(key)
            result["seen"] += 1
            stamp = (int(info.st_size), int(info.st_mtime_ns))
            if known.get(key) == stamp:
                result["unchanged"] += 1
            else:
                named, why = read_strict(path.name)
                library.put_file(
                    folder_id, key, path.name, stamp[0], stamp[1],
                    "ready" if named is not None else "leftover", None if named is not None else why,
                )  # fmt: skip
                result["changed" if key in known else "new"] += 1
            if result["seen"] % EVERY == 0:
                progress(Progress("scanning", result["seen"], None, f"{result['seen']:,} PDFs"))
        result["gone"] = library.mark_gone(folder_id, seen)
        library.scanned(folder_id)
        counts = library.counts(folder_id)
    result.update({"ready": counts["ready"], "leftover": counts["leftover"]})
    return result


__all__ = ["LibraryError", "check_folder", "scan"]
