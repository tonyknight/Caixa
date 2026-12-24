"""A photo library: a Master Folder, and the `.qfoto` folder that describes it."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from types import TracebackType
from typing import Any

from qfoto import __version__, config, database, schema
from qfoto.errors import QfotoError
from qfoto.lock import Lock
from qfoto.months import MONTHS

FOLDER = ".qfoto"


class Library:
    """An open library. Use it in a `with`: closing it leaves the database one ordinary file."""

    def __init__(self, root: Path, read_only: bool = False) -> None:
        self.root = root.resolve()
        self.folder = self.root / FOLDER
        self.read_only = read_only
        self._lock = None if read_only else Lock(self.folder / "lock")
        try:
            self.config = config.read(self.folder / "library.yaml")
            opener = database.open_to_look if read_only else database.open_to_work
            self.database: sqlite3.Connection = opener(self.database_path)
        except BaseException:
            self._release()
            raise

    @property
    def database_path(self) -> Path:
        return self.folder / "data" / "qfoto.db"

    @property
    def thumbnails(self) -> Path:
        return self.folder / "thumbs"

    @property
    def faces(self) -> Path:
        return self.folder / "faces"

    @property
    def gallery(self) -> Path:
        return self.folder / "gallery"

    @property
    def logs(self) -> Path:
        return self.folder / "logs"

    @staticmethod
    def exists(root: Path) -> bool:
        return (root / FOLDER / "library.yaml").is_file()

    @classmethod
    def open(cls, root: Path | str, read_only: bool = False) -> Library:
        """Open the library in a folder."""
        root = Path(root)
        if not cls.exists(root):
            raise QfotoError(f"There is no qfoto library in {root}.")
        return cls(root, read_only)

    @classmethod
    def create(cls, root: Path | str, **settings: Any) -> Library:
        """Make a new library in a folder, which may already have photos in it."""
        root = Path(root)
        if cls.exists(root):
            raise QfotoError(f"There is already a qfoto library in {root}.")
        # A folder qfoto did not fill stays filed as its owner filed it, unless they say otherwise.
        settings.setdefault("file_undated", not _has_files(root))
        folder = root / FOLDER
        (folder / "data").mkdir(parents=True, exist_ok=True)
        settled = config.new(**settings)
        made = database.open_to_work(folder / "data" / "qfoto.db")
        with made:
            made.execute(
                "INSERT INTO cx_library (library_id, schema_version, created_at, created_by_app,"
                " created_by_version) VALUES (?, ?, ?, 'qfoto', ?)",
                (settled.library_id, schema.VERSION, database.now(), __version__),
            )
        database.close(made)
        config.write(folder / "library.yaml", settled)  # last: with it, the library exists
        return cls(root)

    def _release(self) -> None:
        if self._lock is not None:
            self._lock.release()

    def close(self) -> None:
        try:
            if self.read_only:
                self.database.close()
            else:
                database.close(self.database)
        finally:
            self._release()

    def __enter__(self) -> Library:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()


def language_found(root: Path) -> str | None:
    """The language of the month folders already in a folder, such as `2019/7 - Juli`; None when
    there are none, or when they fit no language qfoto knows."""
    names = set()
    for year in root.glob("[12][0-9][0-9][0-9]"):
        if year.is_dir():
            names |= {one.name.split(" - ")[-1] for one in year.iterdir() if one.is_dir()}
    fits = {language: len(names & set(months)) for language, months in MONTHS.items()}
    best = max(fits, key=lambda language: fits[language])
    return best if fits[best] else None


def _has_files(root: Path) -> bool:
    for _folder, folders, files in os.walk(root):
        folders[:] = [name for name in folders if not name.startswith(".")]
        if any(not name.startswith(".") for name in files):
            return True
    return False
