"""A photo library: a Master Folder, and the `.qfoto` folder that describes it."""

from __future__ import annotations

import os
import shlex
import sqlite3
from contextlib import closing
from pathlib import Path
from types import TracebackType
from typing import Any
from urllib.parse import quote

from qfoto import __version__, config, database, schema
from qfoto.errors import QfotoError
from qfoto.lock import Lock
from qfoto.months import MONTHS

FOLDER = ".qfoto"
COPIED = "copied.json"  # in it: the files of a library that was copied whole (see `copying`)


class Library:
    """An open library. Use it in a `with`: closing it leaves the database one ordinary file."""

    def __init__(self, root: Path, read_only: bool = False) -> None:
        self.root = root.resolve()
        self.folder = self.root / FOLDER
        self.read_only = read_only
        _only_ours(self.root)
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

    @staticmethod
    def check_free(root: Path) -> None:
        """Whether a new library can be made in a folder that has none: not where `.qfoto` holds
        something already, unless it is only what qfoto itself had begun when it was stopped."""
        _only_ours(root)
        folder = root / FOLDER
        if (folder / COPIED).is_file():
            raise QfotoError(
                f"A library was being brought to {root} and that was stopped before its end. Bring the"
                " same one again, and it goes on from there."
            )
        maker, photos = _look(folder / "data" / "qfoto.db")
        data = [path.name for path in _files_of(folder / "data" / "qfoto.db")]
        if not photos and _holds(folder, ["data", "lock"]) and _holds(folder / "data", data):
            return
        if maker:
            raise QfotoError(
                f"The settings of the library in {root} are gone ({folder / 'library.yaml'}). Put the"
                f" file back from a copy; or, to begin a new library, move {folder} away first."
            )
        raise QfotoError(
            f"{folder} is there already, and qfoto did not make it. It is left as it is. Choose"
            " another folder, or move that one away first."
        )

    @classmethod
    def create(cls, root: Path | str, **settings: Any) -> Library:
        """Make a new library in a folder, which may already have photos in it."""
        root = Path(root)
        if cls.exists(root):
            raise QfotoError(f"There is already a qfoto library in {root}.")
        cls.check_free(root)
        # A folder qfoto did not fill stays filed as its owner filed it, unless they say otherwise.
        settings.setdefault("file_undated", not has_files(root))
        settled = config.new(**settings)
        folder = root / FOLDER
        (folder / "data").mkdir(parents=True, exist_ok=True)
        _remove_database(folder / "data" / "qfoto.db")  # (one only begun)
        _new_database(folder / "data" / "qfoto.db", settled.library_id)
        config.write(folder / "library.yaml", settled)  # last: with it, the library exists
        return cls(root)

    @classmethod
    def anew(cls, root: Path | str) -> Library:
        """Open a library with an empty database, beside the one it has, if it still has one."""
        root = Path(root)
        if not cls.exists(root):
            raise QfotoError(f"There is no qfoto library in {root}.")
        _only_ours(root)
        library = cls.__new__(cls)
        library.root = root.resolve()
        library.folder = library.root / FOLDER
        library.read_only = False
        library._lock = Lock(library.folder / "lock")
        try:
            library.config = config.read(library.folder / "library.yaml")
            _remove_database(library.new_path)
            library.new_path.parent.mkdir(parents=True, exist_ok=True)
            _new_database(library.new_path, library.config.library_id)
            library.database = library._open_database(library.new_path)
        except BaseException:
            library._release()
            raise
        return library

    @property
    def new_path(self) -> Path:
        return self.folder / "data" / "qfoto.new.db"

    def put_in_place(self) -> None:
        """The new database is complete: it takes the place of the one there was."""
        database.close(self.database)
        aside = self.folder / "data" / "qfoto.old.db"
        _remove_database(aside)
        for old, to in zip(_files_of(self.database_path), _files_of(aside)):
            if old.exists():  # with its side files, so that they never meet the new one
                os.replace(old, to)
        os.replace(self.new_path, self.database_path)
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


def _holds(folder: Path, names: list[str]) -> bool:
    """Whether a folder has only these in it, or is not there."""
    return not folder.is_dir() or set(os.listdir(folder)) <= {".DS_Store", *names}


def _look(path: Path) -> tuple[str | None, bool]:
    """Which program made a library, as its database says, and whether it has photos. The program is
    "" when the tables are not a photo library's, and None when there is nothing to ask."""
    if not path.is_file():
        return None, False
    # Not even SQLite's side files are left beside it. What is still only in them is asked for second.
    for how in ("immutable=1", "mode=ro") if _files_of(path)[0].exists() else ("immutable=1",):
        try:
            with closing(sqlite3.connect(f"file:{quote(str(path))}?{how}", uri=True)) as asked:
                tables = {name for (name,) in asked.execute("SELECT name FROM sqlite_master")}
                if not tables:
                    continue
                if not {"cx_library", "cx_photo"} <= tables:
                    return "", True
                maker = asked.execute("SELECT created_by_app FROM cx_library").fetchone()
                photos = asked.execute("SELECT 1 FROM cx_photo LIMIT 1").fetchone()
                return maker and str(maker[0]), bool(photos)
        except sqlite3.DatabaseError:
            continue  # broken, or in use
    return None, False


def _only_ours(root: Path) -> None:
    """Refuse a library that another program made, before anything in it is touched."""
    maker, _photos = _look(root / FOLDER / "data" / "qfoto.db")
    if maker not in (None, "qfoto"):
        raise QfotoError(
            f"The library in {root / FOLDER} was made by {maker or 'another program'}, not by qfoto,"
            " and is left as it is. To have its photos in qfoto too, import them into another folder:"
            f" qfoto import {shlex.quote(str(root))} --to <another folder>"
        )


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


def has_files(root: Path) -> bool:
    """Whether a folder has any file in it, hidden ones aside."""
    for _folder, folders, files in os.walk(root):
        folders[:] = [name for name in folders if not name.startswith(".")]
        if any(not name.startswith(".") for name in files):
            return True
    return False
