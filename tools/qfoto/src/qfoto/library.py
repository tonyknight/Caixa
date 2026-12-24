"""A photo library: a Master Folder, and the `.qfoto` folder that describes it."""

from __future__ import annotations

import os
import shlex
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
            self.database = self._open_database(self.database_path)
        except BaseException:
            self._release()
            raise

    def _open_database(self, path: Path) -> sqlite3.Connection:
        again = f"Make it again from the photos with: qfoto rebuild {shlex.quote(str(self.root))}"
        if not path.is_file():
            raise QfotoError(f"The library's database, {path}, is gone. {again}")
        opener = database.open_to_look if self.read_only else database.open_to_work
        try:
            return opener(path)
        except sqlite3.OperationalError:
            raise  # it is in use, or the disk is full
        except sqlite3.DatabaseError as error:
            raise QfotoError(f"The library's database, {path}, is broken ({error}). {again}")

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
        _new_database(folder / "data" / "qfoto.db", settled.library_id)
        config.write(folder / "library.yaml", settled)  # last: with it, the library exists
        return cls(root)

    @classmethod
    def anew(cls, root: Path | str) -> Library:
        """Open a library with an empty database, beside the one it has, if it still has one."""
        root = Path(root)
        if not cls.exists(root):
            raise QfotoError(f"There is no qfoto library in {root}.")
        library = cls.__new__(cls)
        library.root = root.resolve()
        library.folder = library.root / FOLDER
        library.read_only = False
        library._lock = Lock(library.folder / "lock")
        try:
            library.config = config.read(library.folder / "library.yaml")
            _remove_database(library._new_path)
            library._new_path.parent.mkdir(parents=True, exist_ok=True)
            _new_database(library._new_path, library.config.library_id)
            library.database = library._open_database(library._new_path)
        except BaseException:
            library._release()
            raise
        return library

    @property
    def _new_path(self) -> Path:
        return self.folder / "data" / "qfoto.new.db"

    def put_in_place(self) -> None:
        """The new database is complete: it takes the place of the one there was."""
        database.close(self.database)
        aside = self.folder / "data" / "qfoto.old.db"
        _remove_database(aside)
        for old, to in zip(_files_of(self.database_path), _files_of(aside)):
            if old.exists():  # with its side files, so that they never meet the new one
                os.replace(old, to)
        os.replace(self._new_path, self.database_path)
        _remove_database(aside)
        self.database = self._open_database(self.database_path)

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


def _new_database(path: Path, library_id: str) -> None:
    made = database.open_to_work(path)
    with made:
        made.execute(
            "INSERT INTO cx_library (library_id, schema_version, created_at, created_by_app,"
            " created_by_version) VALUES (?, ?, ?, 'qfoto', ?)",
            (library_id, schema.VERSION, database.now(), __version__),
        )
    database.close(made)


def _files_of(path: Path) -> list[Path]:
    """A database, and the files SQLite may keep beside it."""
    return [path.with_name(path.name + end) for end in ("-wal", "-shm", "-journal", "")]


def _remove_database(path: Path) -> None:
    for file in _files_of(path):
        file.unlink(missing_ok=True)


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
