"""Undoing the import of a vault, and what of the vaults is Caixa's own (Istanbul/Obsidian, D39).

Before an import, every file of the vaults is kept in the import's snapshot, as a second name of the same file (a hard link),
which takes no room: Caixa never writes into a file that is there, it puts another in its place. The reader is not kept: it is
drawn again from the notes. The database is put back by `caixa.undo` itself.

What somebody changed or added in the vaults since the import is not lost by undoing it."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Callable, Optional

from caixa import readme
from caixa.box import Box
from caixa.parallel import USUAL_WORKERS

from . import FOLDER, README, git, reader, store
from .files import Mirror, sha256, write_text
from .git import GIT

_AFTER = "after.json"
_README = "README.md"


def _root(box: Box) -> Path:
    return box.root / FOLDER


def _files(root: Path) -> list[str]:
    """All files of the vaults: not the reader's, and not a repository's own."""
    found = []
    for at, folders, files in os.walk(root):
        here = Path(at)
        folders[:] = [name for name in folders if not (here == root and name == reader.FOLDER) and name != GIT]
        found += [(here / name).relative_to(root).as_posix() for name in files if not (here == root and name == "index.html")]
    return sorted(found)


def _repositories(root: Path) -> list[str]:
    """The vaults that have a repository."""
    return sorted(one.name for one in root.iterdir() if (one / GIT).is_dir()) if root.is_dir() else []


def _marks(root: Path) -> dict[str, str]:
    return {path: sha256((root / path).read_bytes()) for path in _files(root) if not (root / path).is_symlink()}


def _second(source: Path, target: Path) -> None:
    """The same file under another name, or a copy where the disk has no such thing."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target, follow_symlinks=False)
    except OSError:
        shutil.copy2(source, target, follow_symlinks=False)


def _second_repository(source: Path, target: Path) -> None:
    """A repository's objects never change, so they are linked; Git writes into its other files, so they are copied."""
    for at, _folders, files in os.walk(source):
        inside = Path(at).relative_to(source)
        (target / inside).mkdir(parents=True, exist_ok=True)
        for name in files:
            if inside.parts[:1] == ("objects",):
                _second(Path(at) / name, target / inside / name)
            else:
                shutil.copy2(Path(at) / name, target / inside / name)


def keep(box: Box, to: Path) -> None:
    """The vaults as they are, before an import."""
    root = _root(box)
    (to / "files").mkdir(parents=True, exist_ok=True)
    for path in _files(root):
        _second(root / path, to / "files" / path)
    for name in _repositories(root):
        _second_repository(root / name / GIT, to / "repositories" / name)
    if (said := box.root / _README).is_file():
        shutil.copy2(said, to / _README)


def came_in(box: Box, to: Path) -> None:
    """The import has ended: what is there now is Caixa's, and what is found changed later is somebody's."""
    write_text(to / _AFTER, json.dumps(_marks(_root(box)), ensure_ascii=False))


def put_back(box: Box, kept: Path, progress: Optional[Callable[[int, int, str], None]] = None) -> dict[str, int]:
    """The vaults as they were before the import. Says how many files went, and how many were put back."""
    root, saved = _root(box), kept / "files"
    if not saved.is_dir():
        return {"removed": 0, "back": 0}
    try:
        after: dict[str, str] = json.loads((kept / _AFTER).read_text("utf-8"))
    except (OSError, ValueError):
        after = _marks(root)
    before = _marks(saved)
    leaving = {path: {now} for path, now in after.items() if path not in before}
    part = root / reader.FOLDER / "part"
    total = len(before)
    done = Mirror(root, part).make(
        before,
        lambda path: ((saved / path).read_bytes(), (saved / path).stat().st_mtime),
        {path: {now} for path, now in after.items()},
        leaving,
        USUAL_WORKERS,
        lambda count: progress(count, total, "") if progress else None,
    )
    if done.failed:
        path, reason = next(iter(done.failed.items()))
        raise OSError(f"{path} could not be put back: {reason}")
    repositories = kept / "repositories"
    had = {one.name for one in repositories.iterdir()} if repositories.is_dir() else set()
    for name in {*had, *_repositories(root)}:
        here = root / name / GIT
        if name in had:
            shutil.rmtree(part / name, ignore_errors=True)
            _second_repository(repositories / name, part / name)
        shutil.rmtree(here, ignore_errors=True)
        if name in had:
            here.parent.mkdir(parents=True, exist_ok=True)
            os.rename(part / name, here)
        elif here.parent.is_dir() and not any(here.parent.iterdir()):
            here.parent.rmdir()
    shutil.rmtree(part, ignore_errors=True)
    if (kept / _README).is_file() and README not in (kept / _README).read_text("utf-8", "replace"):
        readme.untell(box, README)  # (it came with this import; one that spoke of the notes before it still does)
    return {"removed": len(leaving), "back": len(done.written)}


def written(box: Box) -> set[Path]:
    """Every file in the folder of the vaults that is Caixa's own: the reader, the repositories, and the notes that nobody changed."""
    root = _root(box)
    found: set[Path] = set()
    vaults = store.vaults_of(box)
    if (root / reader.FOLDER).is_dir():
        found |= {root / "index.html", *(p for p in (root / reader.FOLDER).rglob("*") if p.is_file())}
    if not vaults:
        return found
    with box.master(read_only=True) as master:
        for row in vaults.values():
            for one in store.known(master, row).values():
                file = root / row.name / one.path
                if file.is_file() and not file.is_symlink() and sha256(file.read_bytes()) == one.sha256:
                    found.add(file)
            if row.commit is not None and git.ours(root / row.name):
                found |= {p for p in (root / row.name / GIT).rglob("*") if p.is_file()}
    return found


__all__ = ["came_in", "keep", "put_back", "written"]
