"""What a library knows, kept before an import and put back after it: for a program with an undo.

Kept, in a folder of the caller's: the database, the settings, the people file, the albums, the list of
photos other programs edited, and which files are in the Master Folder. The photos themselves are not
copied: an import only adds, so putting back is taking out what it brought. Nothing else is deleted: a
file that was there before, or that a person put there since, stays, and is taken up as a scan would.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import unicodedata
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from typing import Any, Callable

from qfoto import (
    albums,
    config,
    giving,
    index,
    live,
    naming,
    originals,
    people,
    scan,
    thumbnails,
)
from qfoto.errors import QfotoError
from qfoto.exiftool import find
from qfoto.files import write_text
from qfoto.copying import copied, tidy
from qfoto.library import FOLDER, Library

DATABASE = "qfoto.db"
SETTINGS = "library.yaml"
BESIDE = (  # below .qfoto
    *(SETTINGS, people.FILE, albums.FILE, f"data/{originals.FILE}", f"data/{live.FILE}"),
)
FILES = "files.json"  # those there before the import
CAME = "came.json"  # the photos it brought
OTHERS = "others.json"  # the other files, when a library came whole

Progress = Callable[[int, int, str], None]


def keep(root: Path, folder: Path) -> None:
    """Keep what the library in `root` knows, in `folder`. There may be no library yet."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    if Library.exists(root):
        with Library.open(root) as library:
            with closing(sqlite3.connect(folder / DATABASE)) as copy:
                library.database.backup(copy)
            for name in BESIDE:
                if (library.folder / name).is_file():
                    shutil.copy2(library.folder / name, folder / Path(name).name)
    write_text(folder / FILES, json.dumps(_files(root), ensure_ascii=False))


def came_in(root: Path, folder: Path) -> int:
    """Note what an import brought since `keep`: how many photos and videos."""
    before = _read(folder, FILES)
    if before is None:
        raise QfotoError(f"Nothing was kept in {folder}.")
    there = set(before)
    came: list[list[str]] = []
    if Library.exists(root):
        with Library.open(root, read_only=True) as library:
            came = [
                [path, original]
                for path, original in library.database.execute(
                    "SELECT file_path, original_sha256 FROM cx_photo"
                    " WHERE missing_since IS NULL ORDER BY photo_id"
                )
                if path not in there
            ]
    others: list[str] = []
    if not (folder / DATABASE).is_file():  # there was none: this one may have come whole
        others = [
            name
            for name in copied(root) or []
            if not name.startswith(f"{FOLDER}/") and name not in there
        ]
    write_text(folder / CAME, json.dumps(came, ensure_ascii=False))
    write_text(folder / OTHERS, json.dumps(others, ensure_ascii=False))
    return len(came)


def put_back(
    root: Path,
    folder: Path,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
) -> int:
    """The library as `keep` found it: what came in is deleted, and says how many photos that was."""
    came, before = _read(folder, CAME), _read(folder, FILES)
    if came is None or before is None:
        raise QfotoError(f"{folder} does not say what came in, so nothing was taken out.")
    find()
    if not Library.exists(root):
        if copied(root) is not None:  # one that was to come whole, and was stopped
            _delete(root, _read(folder, OTHERS) or [])
            shutil.rmtree(root / FOLDER)
            tidy(root, root.parent)
        return 0
    _delete(root, _others(root, folder))
    with Library.open(root) as library:
        removed = _take_out(library, came, set(before))
        was_there = (folder / DATABASE).is_file()
        if was_there or _files(library.root):
            if was_there:
                _restore(library, folder)
            _follow(library, workers, progress)
            return removed
    shutil.rmtree(root / FOLDER)
    page = index.page(root)
    if page is not None:
        page.unlink()
    tidy(root, root.parent)
    return removed


def _others(root: Path, folder: Path) -> list[str]:
    """Of the files that came with a library, those that are no photo of it: photos are found by what
    they are, wherever they are now."""
    with Library.open(root, read_only=True) as library:
        ask = "SELECT file_path FROM cx_photo UNION SELECT file_path FROM cx_sidecar"
        known = {path for (path,) in library.database.execute(ask)}
    return [name for name in _read(folder, OTHERS) or [] if _nfc(name) not in known]


def _delete(root: Path, names: list[str]) -> None:
    for name in names:
        (root / name).unlink(missing_ok=True)
    folders = {(root / name).parent for name in names}
    for folder in sorted(folders, key=lambda one: len(one.parts), reverse=True):
        tidy(folder, root)


def _nfc(name: str) -> str:
    return unicodedata.normalize("NFC", name)


def _take_out(library: Library, came: list[list[str]], before: set[str]) -> int:
    """Delete the photos that came in, wherever they are now, with their sidecars."""
    ask = library.database.execute
    beside: dict[int, list[str]] = defaultdict(list)
    for photo_id, path in ask("SELECT photo_id, file_path FROM cx_sidecar"):
        beside[photo_id].append(path)
    at: dict[str, tuple[int, str]] = {}
    marked: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for photo_id, path, original in ask(
        "SELECT photo_id, file_path, original_sha256 FROM cx_photo WHERE missing_since IS NULL"
    ):
        if path not in before:
            at[path] = (photo_id, original)
            marked[original].append((photo_id, path))
    removed = 0
    folders = set()
    for path, original in came:
        photo_id, held = at.get(path, (0, ""))
        if held != original:  # it has moved since: the one photo that has its fingerprint
            if len(marked[original]) != 1:
                continue
            ((photo_id, path),) = marked[original]
        for one in [path, *(name for name in beside[photo_id] if name not in before)]:
            (library.root / one).unlink(missing_ok=True)
            folders.add((library.root / one).parent)
        removed += 1
    for folder in sorted(folders, key=lambda one: len(one.parts), reverse=True):
        tidy(folder, library.root)
    return removed


def _restore(library: Library, folder: Path) -> None:
    """Put back the database and what is beside it, but for videos that were given away since."""
    before = library.config
    shutil.copy2(folder / DATABASE, library.new_path)
    library.put_in_place()
    for name in BESIDE:
        kept, here = folder / Path(name).name, library.folder / name
        if kept.is_file():
            shutil.copy2(kept, here)
        else:
            here.unlink(missing_ok=True)
    library.config = config.read(library.folder / SETTINGS)
    giving.again(library, before)
    thumbnails.tidy(library)  # first: a photo a person put there may take the name of one that went


def _follow(library: Library, workers: int | None, progress: Progress | None) -> None:
    """The gallery, thumbnails and faces of the photos that are there now, whoever put them there."""
    with index.keeping(library) as changes:
        changes.whole = True
        one = scan.Scan(library, workers, lambda: False)
        one.run(progress)
        if one.touched:
            originals.save(library)
            live.save(library)
        scan.draw(library, one.report, changes.photos, workers, progress, lambda: False)


def _files(root: Path) -> list[str]:
    """The files a person can see in the Master Folder, but for the gallery's page."""
    page = index.page(root)
    found = []
    for folder, folders, files in os.walk(root):
        folders[:] = [name for name in folders if not name.startswith(".")]
        found += [
            naming.as_stored(Path(folder, name), root)
            for name in files
            if not name.startswith(".") and Path(folder, name) != page
        ]
    return found


def _read(folder: Path, name: str) -> list[Any] | None:
    try:
        return list(json.loads((folder / name).read_text("utf-8")))
    except (OSError, ValueError):
        return None
