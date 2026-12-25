"""Taking back what an import brought (D36). Nothing is deleted: the files go into a folder that the caller names."""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Sequence

from qaudio import answers, arrivals, index, naming, playlists, reading
from qaudio.errors import QaudioError
from qaudio.everyone import Everyone
from qaudio.parallel import Workers
from qaudio.reading import Cancelled, Progress, never
from qaudio.rows import Rows
from qaudio.vault import Vault

BATCH = 100  # files a worker moves at a time


@dataclass(frozen=True)
class Import:
    """An import, and how many recordings it brought are here."""

    number: str
    how: str  # "copy", "move", "in place", or "scan": put there by hand
    source: str | None
    started: str
    finished: str | None
    recordings: int


@dataclass
class Report:
    taken: list[tuple[str, Path]] = field(default_factory=list)  # where it was, and is now
    missing: list[str] = field(default_factory=list)  # those that were not there any more
    failed: list[tuple[str, str]] = field(default_factory=list)  # and why
    stopped: bool = False


def imports(vault: Vault) -> list[Import]:
    """Every import of which something is here, the first one first."""
    return [Import(*row) for row in vault.database.execute(
        "SELECT import_uuid, how, source, started_at, finished_at, count(*) FROM cx_import JOIN cx_recording USING (import_id)"
        " GROUP BY import_id ORDER BY started_at, import_id")]  # fmt: skip


def take_back(
    vault: Vault,
    number: str,
    to: Path | str,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Report:
    """Put the files an import brought into a folder, in folders as they were here, and forget them."""
    to = Path(to).expanduser().resolve()
    if to == vault.root or vault.root in to.parents:
        raise QaudioError(f"{to} is in the vault. What is taken back goes somewhere else.")
    found = {one.number: one for one in imports(vault)}.get(number)
    if found is None:
        raise QaudioError(f"Nothing is here of an import {number}.")
    if found.how not in ("copy", "move"):
        raise QaudioError("Those files were not brought in by qaudio: they were there already.")
    ask, report = vault.database.execute, Report()
    rows = ask(
        "SELECT recording_id, file_path FROM cx_recording JOIN cx_import USING (import_id) WHERE import_uuid = ? ORDER BY file_path",
        (number,),
    ).fetchall()

    def take(some: Sequence[tuple[int, str]]) -> list[tuple[int, str, Path | str | None]]:
        return [(one, path, _put(vault.root / path, to / path)) for one, path in some]

    done = 0
    with index.keeping(vault) as changes:
        with Workers(workers) as pool:
            for some in pool.in_order(take, reading.pieces(rows, BATCH), cancelled):
                gone = []
                for one, path, where in some:
                    if isinstance(where, str):
                        report.failed.append((path, where))
                        continue
                    if where is None:
                        report.missing.append(path)
                    else:
                        report.taken.append((path, where))
                    gone.append(one)
                with vault.database:
                    vault.database.executemany(
                        "DELETE FROM cx_recording WHERE recording_id = ?", ((one,) for one in gone)
                    )
                changes.recordings.update(gone)
                done += len(some)
                if progress is not None:
                    progress("taking back", len(rows), done, some[-1][1])
        report.stopped = done < len(rows)
        with vault.database:
            Rows(
                vault.database, Everyone(vault.database, answers.read(vault.folder / answers.FILE))
            ).settle()
            if len(report.taken) + len(report.missing) == len(rows):
                ask("DELETE FROM cx_import WHERE import_uuid = ?", (number,))
                arrivals.taken_back(vault.folder, number)
        playlists.keep(vault)
    _tidy(vault.root, [path for path, _where in report.taken])
    return report


def _put(file: Path, there: Path) -> Path | str | None:
    """Where the file is now; why it is not; or nothing, when there is none."""
    try:
        if not file.exists():
            return None
        there.parent.mkdir(parents=True, exist_ok=True)
        if file.stat().st_dev == there.parent.stat().st_dev:
            return naming.place(file, there.parent, there.name)
        # Another disk: a copy, which is read again before the file goes.
        handle, made = tempfile.mkstemp(dir=there.parent, prefix=".qaudio-")
        os.close(handle)
        waits = Path(made)
        try:
            shutil.copy2(file, waits)
            if reading.of_file(file) != reading.of_file(waits):
                return "its copy is not the same as the file: the disk may be failing"
            put = naming.place(waits, there.parent, there.name)
        finally:
            waits.unlink(missing_ok=True)
        file.unlink()
        return put
    except OSError as error:
        return error.strerror or str(error)


def _tidy(root: Path, paths: Sequence[str]) -> None:
    """Remove the folders that nothing is left in."""
    above = {one for path in paths for one in PurePosixPath(path).parents if one.name}
    for one in sorted(above, key=lambda one: -len(one.parts)):
        folder = root / one
        try:
            if set(os.listdir(folder)) <= {".DS_Store"}:
                (folder / ".DS_Store").unlink(missing_ok=True)
                folder.rmdir()
        except OSError:
            pass
