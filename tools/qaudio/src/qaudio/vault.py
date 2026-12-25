"""A vault: a folder of audio, and the `.qaudio` folder that describes it."""

from __future__ import annotations

import os
import shlex
import sqlite3
from contextlib import closing
from pathlib import Path
from types import TracebackType
from typing import Any
from urllib.parse import quote

from qaudio import __version__, answers, config, database, purposes, schema
from qaudio.errors import QaudioError
from qaudio.files import write_text
from qaudio.lock import Lock

FOLDER = ".qaudio"
PLAYLISTS = "Playlists"

# What another program leaves in a folder that it keeps, and what the program is called.
KEPT_BY = {
    ".qfoto": "qfoto",
    "iTunes Library.itl": "iTunes",
    "iTunes Library.xml": "iTunes",
    "iTunes Music Library.xml": "iTunes",
    "*.musiclibrary": "Apple Music",
    "*.photoslibrary": "Apple Photos",
}


class Vault:
    """An open vault. Use it in a `with`: closing it leaves the database one ordinary file."""

    def __init__(self, root: Path, read_only: bool = False) -> None:
        self.root = root.resolve()
        self.folder = self.root / FOLDER
        self.read_only = read_only
        _only_ours(self.root)
        self._lock = None if read_only else Lock(self.folder / "lock")
        try:
            self.config = config.read(self.folder / config.FILE)
            self.purpose = self._read_purpose()
            self.database = self._open_database(self.database_path)
        except BaseException:
            self._release()
            raise

    def _read_purpose(self) -> purposes.Purpose:
        path = self.folder / purposes.FILE
        if not path.is_file():
            raise QaudioError(f"{path}, which says what this vault is for, is gone. Put it back.")
        return purposes.read(path)

    def _open_database(self, path: Path) -> sqlite3.Connection:
        again = f"Make it again from the files with: qaudio rebuild {shlex.quote(str(self.root))}"
        if not path.is_file():
            raise QaudioError(f"The vault's database, {path}, is gone. {again}")
        opener = database.open_to_look if self.read_only else database.open_to_work
        try:
            return opener(path)
        except sqlite3.OperationalError:
            raise  # it is in use, or the disk is full
        except sqlite3.DatabaseError as error:
            raise QaudioError(f"The vault's database, {path}, is broken ({error}). {again}")

    @property
    def name(self) -> str:
        """What the vault is called: its folder's name."""
        return self.root.name

    @property
    def database_path(self) -> Path:
        return self.folder / "data" / "qaudio.db"

    @property
    def covers(self) -> Path:
        return self.folder / "covers"

    @property
    def page(self) -> Path:
        return self.folder / "page"

    @property
    def logs(self) -> Path:
        return self.folder / "logs"

    @property
    def playable(self) -> Path:
        return self.folder / "playable"

    @property
    def playlists(self) -> Path:
        return self.root / PLAYLISTS

    @staticmethod
    def exists(root: Path) -> bool:
        return (root / FOLDER / config.FILE).is_file()

    @classmethod
    def open(cls, root: Path | str, read_only: bool = False) -> Vault:
        """Open the vault in a folder."""
        root = Path(root)
        if not cls.exists(root):
            raise QaudioError(f"There is no qaudio vault in {root}.")
        return cls(root, read_only)

    @staticmethod
    def check_free(root: Path, in_place: bool = False) -> None:
        """Whether a new vault can be made in a folder that has none. Not where `.qaudio` holds something
        already, unless it is only what qaudio itself had begun when it was stopped; and not where another
        program keeps its library, unless its files are to be used where they lie."""
        _only_ours(root)
        keeper = kept_by(root)
        if keeper and (not in_place or keeper in ("qfoto", "Apple Photos")):
            raise QaudioError(
                f"{root} is kept by {keeper}. qaudio does not file anything there. Choose another folder"
                + ("." if in_place else ", or use this one where it lies (--in-place).")
            )
        if vault_around(root):
            raise QaudioError(
                f"{root} is inside the vault {vault_around(root)}. A vault cannot have another in it."
            )
        within = [one.name for one in vaults_in(root)]
        if within:
            those = " and ".join(filter(None, [", ".join(within[:-1]), within[-1]]))
            raise QaudioError(
                f"{root} has {'a vault' if len(within) == 1 else 'vaults'} in it already: {those}. A vault cannot have"
                f" another in it. Choose one of them, or a new folder beside {'it' if len(within) == 1 else 'them'}."
            )
        folder = root / FOLDER
        maker, recordings = _look(folder / "data" / "qaudio.db")
        data = [path.name for path in _files_of(folder / "data" / "qaudio.db")]
        begun = ["data", "lock", purposes.FILE, answers.FILE]
        if not recordings and _holds(folder, begun) and _holds(folder / "data", data):
            return
        if maker:
            raise QaudioError(
                f"The settings of the vault in {root} are gone ({folder / config.FILE}). Put the file back"
                f" from a copy; or, to begin a new vault, move {folder} away first."
            )
        raise QaudioError(
            f"{folder} is there already, and qaudio did not make it. It is left as it is. Choose"
            " another folder, or move that one away first."
        )

    @classmethod
    def create(cls, root: Path | str, purpose: str = "music", **settings: Any) -> Vault:
        """Make a new vault in a folder, which may already have audio in it."""
        root = Path(root)
        if cls.exists(root):
            raise QaudioError(f"There is already a qaudio vault in {root}.")
        settled = config.new(**settings)
        said = purposes.text(purpose)
        cls.check_free(root, settled.in_place)
        folder = root / FOLDER
        (folder / "data").mkdir(parents=True, exist_ok=True)
        _remove_database(folder / "data" / "qaudio.db")  # (one only begun)
        _new_database(folder / "data" / "qaudio.db", settled.vault_id, purpose)
        write_text(folder / purposes.FILE, said)
        if not (folder / answers.FILE).exists():
            answers.write(folder / answers.FILE, answers.Answers())
        config.write(folder / config.FILE, settled)  # last: with it, the vault exists
        return cls(root)

    @classmethod
    def anew(cls, root: Path | str) -> Vault:
        """Open a vault with an empty database, beside the one it has, if it still has one."""
        root = Path(root)
        if not cls.exists(root):
            raise QaudioError(f"There is no qaudio vault in {root}.")
        _only_ours(root)
        vault = cls.__new__(cls)
        vault.root = root.resolve()
        vault.folder = vault.root / FOLDER
        vault.read_only = False
        vault._lock = Lock(vault.folder / "lock")
        try:
            vault.config = config.read(vault.folder / config.FILE)
            vault.purpose = vault._read_purpose()
            _remove_database(vault.new_path)
            vault.new_path.parent.mkdir(parents=True, exist_ok=True)
            _new_database(vault.new_path, vault.config.vault_id, vault.purpose.purpose)
            vault.database = vault._open_database(vault.new_path)
        except BaseException:
            vault._release()
            raise
        return vault

    @property
    def new_path(self) -> Path:
        return self.folder / "data" / "qaudio.new.db"

    def put_in_place(self) -> None:
        """The new database is complete: it takes the place of the one there was."""
        database.close(self.database)
        aside = self.folder / "data" / "qaudio.old.db"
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

    def __enter__(self) -> Vault:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()


def kept_by(root: Path) -> str | None:
    """Which other program keeps a folder, as far as one can see from what lies in it."""
    for sign, program in KEPT_BY.items():
        if next(root.glob(sign), None) is not None:
            return program
    return None


def vaults_in(root: Path) -> list[Path]:
    """The vaults directly inside a folder, by name."""
    if not root.is_dir():
        return []
    found = [one for one in root.iterdir() if not one.name.startswith(".") and Vault.exists(one)]
    return sorted(found, key=lambda one: (one.name.casefold(), one.name))


def vault_around(root: Path) -> Path | None:
    """The vault a folder is somewhere inside of."""
    return next((one for one in root.resolve().parents if Vault.exists(one)), None)


def _holds(folder: Path, names: list[str]) -> bool:
    """Whether a folder has only these in it, or is not there."""
    return not folder.is_dir() or set(os.listdir(folder)) <= {".DS_Store", *names}


def _look(path: Path) -> tuple[str | None, bool]:
    """Which program made a vault, as its database says, and whether it has recordings. The program is
    "" when the tables are not a vault's, and None when there is nothing to ask."""
    if not path.is_file():
        return None, False
    # Not even SQLite's side files are left beside it. What is still only in them is asked for second.
    for how in ("immutable=1", "mode=ro") if _files_of(path)[0].exists() else ("immutable=1",):
        try:
            with closing(sqlite3.connect(f"file:{quote(str(path))}?{how}", uri=True)) as asked:
                tables = {name for (name,) in asked.execute("SELECT name FROM sqlite_master")}
                if not tables:
                    continue
                if not {"cx_vault", "cx_recording"} <= tables:
                    return "", True
                maker = asked.execute("SELECT created_by_app FROM cx_vault").fetchone()
                recordings = asked.execute("SELECT 1 FROM cx_recording LIMIT 1").fetchone()
                return maker and str(maker[0]), bool(recordings)
        except sqlite3.DatabaseError:
            continue  # broken, or in use
    return None, False


def _only_ours(root: Path) -> None:
    """Refuse a vault that another program made, before anything in it is touched."""
    maker, _recordings = _look(root / FOLDER / "data" / "qaudio.db")
    if maker not in (None, "qaudio"):
        raise QaudioError(
            f"The vault in {root / FOLDER} was made by {maker or 'another program'}, not by qaudio, and"
            " is left as it is. To have its audio in qaudio too, import it into another folder:"
            f" qaudio import {shlex.quote(str(root))} --to <another folder>"
        )


def _new_database(path: Path, vault_id: str, purpose: str) -> None:
    made = database.open_to_work(path)
    with made:
        made.execute(
            "INSERT INTO cx_vault (vault_id, schema_version, created_at, created_by_app,"
            " created_by_version, purpose) VALUES (?, ?, ?, 'qaudio', ?, ?)",
            (vault_id, schema.VERSION, database.now(), __version__, purpose),
        )
    database.close(made)


def _files_of(path: Path) -> list[Path]:
    """A database, and the files SQLite may keep beside it."""
    return [path.with_name(path.name + end) for end in ("-wal", "-shm", "-journal", "")]


def _remove_database(path: Path) -> None:
    for file in _files_of(path):
        file.unlink(missing_ok=True)
