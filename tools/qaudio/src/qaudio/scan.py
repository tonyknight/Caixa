"""Keeping a vault in step with its files (Rules, section 9). A folder used where it lies is taken in this
way too: nothing in it is moved, renamed or changed."""

from __future__ import annotations

import os
import sqlite3
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from typing import Sequence

from qaudio import (
    answers,
    arrivals,
    bring,
    covers,
    describe,
    index,
    m3u,
    names,
    naming,
    playable,
    playlists,
    reading,
    rows,
    source as sources,
)
from qaudio.arrivals import Arrivals
from qaudio.database import now
from qaudio.errors import QaudioError
from qaudio.everyone import Everyone
from qaudio.filing import Albums, Filing, Item, meet, plan, together
from qaudio.log import Log
from qaudio.parallel import Workers
from qaudio.reading import Cancelled, Progress, never
from qaudio.rows import File, Rows
from qaudio.tags import FILE_NAME
from qaudio.vault import Vault

STATS = 200  # files a worker looks up at a time
BATCH = 200  # recordings in one transaction
PROTECTED = "copy-protected"


@dataclass
class Report:
    """What a scan found."""

    added: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    again: list[str] = field(default_factory=list)  # as they were, but read otherwise now
    moved: list[tuple[str, str]] = field(default_factory=list)  # from, and to
    # Out of `Unsorted` and `Undated`, or of the folder of what was their show; and only the latter.
    filed: list[tuple[str, str]] = field(default_factory=list)
    regrouped: list[tuple[str, str]] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    found_again: list[str] = field(default_factory=list)
    left: list[tuple[str, str]] = field(default_factory=list)  # and why
    failed: list[tuple[str, str]] = field(default_factory=list)
    copies: playable.Copies = field(default_factory=playable.Copies)
    playlists: playlists.Report = field(default_factory=playlists.Report)
    lists: list[Path] = field(default_factory=list)  # of other programs, that are there
    stopped: bool = False
    log: Path | None = None

    def __bool__(self) -> bool:
        """Whether anything is different."""
        return bool(
            self.added
            or self.changed
            or self.again
            or self.moved
            or self.filed
            or self.missing
            or self.found_again
            or self.copies.made
            or self.playlists
        )


@dataclass
class _Row:
    recording_id: int
    path: str
    size: int
    modified: str
    sha256: str
    sound: str
    missing: bool
    current: bool  # read by this version of the reader, and without an error


def scan(
    vault: Vault,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Report:
    """Find what is new, changed, moved, gone or back again in a vault's folder."""
    followed = bring.follow(vault)
    with index.keeping(vault) as changes:
        report = _Scan(vault, changes.recordings).run(
            workers, progress, cancelled, settle=changes.whole or followed
        )
        report.playlists = playlists.keep(vault)
        if report.lists and not report.stopped:
            there = "SELECT file_path, recording_id FROM cx_recording WHERE missing_since IS NULL"
            where = {vault.root / path: one for path, one in vault.database.execute(there)}
            if m3u.take(vault, report.lists, where):
                report.playlists += playlists.keep(vault)
    if not report.stopped and bring.marked(vault.database):  # two names turned out to be one
        report.again += again(vault, workers=workers).again
    return report


def again(vault: Vault, *, workers: int | None = None) -> Report:
    """Read only those files again that are marked: who made them is seen otherwise now."""
    with index.keeping(vault) as changes:
        return _Scan(vault, changes.recordings, only_marked=True).run(
            workers, None, never, settle=True
        )


def anew(
    vault: Vault,
    before: Arrivals,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Report:
    """Fill an empty database. `before`: when and how each recording came in, as far as it is written."""
    return _Scan(vault, set(), before=before).run(workers, progress, cancelled, settle=True)


class _Scan:
    def __init__(
        self,
        vault: Vault,
        changed: set[int],
        only_marked: bool = False,
        before: Arrivals | None = None,
    ) -> None:
        self.only_marked = only_marked
        self.before = before
        self.keep_all = only_marked or before is not None  # where they are
        self.imports: dict[str, int] = {}  # those of the database there was, by their number
        self.vault, self.root, self.database, self.changed = (
            vault,
            vault.root,
            vault.database,
            changed,
        )
        self.report = Report()
        self.everyone = Everyone(self.database, answers.read(vault.folder / answers.FILE))
        self.rows = Rows(self.database, self.everyone, vault.purpose.centre)
        self.known = {
            path: _Row(
                number,
                path,
                size,
                modified,
                sha256,
                heard,
                bool(missing),
                reader == self.rows.reader and error is None,
            )
            for number, path, size, modified, sha256, heard, missing, reader, error in self.database.execute(
                "SELECT recording_id, file_path, file_size_bytes, file_modified_at, file_sha256, sound_sha256, missing_since IS NOT"
                " NULL, reader_version, read_error FROM cx_recording"
            )
        }
        self.import_id: int | None = None

    def run(
        self, workers: int | None, progress: Progress | None, cancelled: Cancelled, settle: bool
    ) -> Report:
        started = now()
        self.log = Log(self.vault.logs, "scan" if self.before is None else "rebuild")
        if self.only_marked:
            found = sources.Found(
                self.root, [self.root / path for path in bring.marked(self.database)]
            )
        else:
            found = sources.look(self.root)
            self._be_sure(found)
            self.report.lists = found.lists
        for path, why in found.failed:
            self._fail(self._stored(path), why)
        try:
            with Workers(workers) as self.workers:
                self.workers.expect(len(found.files))
                there, wanted = self._compare(found.files)
                items = self._read(wanted, progress, cancelled)
                if not self.report.stopped:
                    self._note_gone(there, [self._stored(path) for path, _why in found.failed])
                    meet(items, self.everyone)
                    with self.database:
                        bring.join(self.database, self.everyone)
                    plan(items, Albums(self.everyone, self.database, self._judged(items)))
                    self._sort(items)
                    self._write(items)
                    self._mark_missing()
                    if self.report.regrouped:
                        describe.left_behind(self.vault, self.report.regrouped)
                        found.pictures = [one for one in found.pictures if one.exists()]
                        found.abouts = [one for one in found.abouts if one.exists()]
                    complete = covers.keep(
                        self.vault,
                        self.workers,
                        self.changed,
                        None if self.only_marked else found.pictures,
                        False,
                        progress,
                        cancelled,
                    )
                    for one, why in describe.follow(
                        self.vault, self.workers, self.changed, found.abouts
                    ).failed:
                        self._fail(one, why)
                    self.report.copies = copies = playable.keep(
                        self.vault, self.workers, self.changed, progress, cancelled
                    )
                    for one, why in copies.failed:
                        self._fail(one, why)
                    self.report.stopped = copies.stopped or not complete
        finally:
            self._end(started, settle)
        return self.report

    def _be_sure(self, found: sources.Found) -> None:
        """A folder that cannot be read, or has nothing in it, is no reason to call everything missing."""
        there = sum(not row.missing for row in self.known.values()) or len(
            self.before.sounds if self.before else ()
        )
        for path, why in found.failed:
            if path == self.root or path.parent == self.root:
                raise QaudioError(f"{path} cannot be read: {why}. Nothing was changed.")
        if there and not found.files:
            raise QaudioError(
                f"Nothing was found in {self.root}, where {there:,} files should be. Is its disk there? Nothing was changed."
            )

    # --- comparing ---

    def _stored(self, path: Path) -> str:
        """A path as the database writes it. On a disk that tells `é` written in two ways apart, it stays as
        the disk has it, or nothing could open it."""
        raw = path.relative_to(self.root).as_posix()
        plain = raw if raw.isascii() else unicodedata.normalize("NFC", raw)
        return plain if plain == raw or (self.root / plain).exists() else raw

    def _compare(self, files: Sequence[Path]) -> tuple[set[str], list[Path]]:
        """The files that are there, and those that are not as the database has them."""
        there: set[str] = set()
        wanted: list[Path] = []
        back: list[_Row] = []
        for piece, stats in self.workers.in_order(
            lambda some: (some, _stats(some)), reading.pieces(files, STATS)
        ):
            for path, stat in zip(piece, stats):
                if stat is None:
                    continue  # gone while we looked
                stored = self._stored(path)
                there.add(stored)
                row = self.known.get(stored)
                if (
                    row is None
                    or not row.current
                    or (row.size, row.modified)
                    != (stat.st_size, rows.modified_at(stat.st_mtime_ns))
                ):
                    wanted.append(path)
                elif row.missing:
                    back.append(row)
        with self.database:
            for row in back:
                self._found_again(row)
        return there, wanted

    def _read(
        self, paths: Sequence[Path], progress: Progress | None, cancelled: Cancelled
    ) -> list[Item]:
        """The files that are new or changed, with their tags and fingerprints."""
        items: list[Item] = []
        seen = 0
        for one in reading.read(
            self.workers,
            paths,
            self.root if self.vault.purpose.centre == "show" else None,
            progress,
            cancelled,
        ):
            seen += 1
            stored = self._stored(one.path)
            if one.why:
                self._unreadable(stored, one.why)
            elif one.item is None:
                continue
            elif one.item.sound.protected:
                self.report.left.append((stored, PROTECTED))
            else:
                one.item.place = stored
                one.item.folder = together(PurePosixPath(stored).parent)
                items.append(one.item)
        known: list[Item] = []
        if seen == len(paths):
            seen = 0
            for item, said in reading.fingerprints(self.workers, items, progress, cancelled):
                seen += 1
                if isinstance(said, str):
                    self._unreadable(item.place, said)
                else:
                    item.known = said
                    known.append(item)
            paths = items  # type: ignore[assignment]
        self.report.stopped = seen < len(paths) or cancelled()
        self._numbered(known)
        return known

    def _numbered(self, items: Sequence[Item]) -> None:
        """An episode's number that only the name had with which it came."""
        if not items or self.vault.purpose.centre != "show":
            return
        numbers = arrivals.by_name(self.database)
        if self.before:
            said = self.before.sounds.items()
            numbers |= {heard: one["number"] for heard, one in said if "number" in one}
        for item in items:
            tags = item.tags
            number = numbers.get(item.known[1]) if item.known else None
            if number and "cx_track_number" not in tags.values:
                tags.values["cx_track_number"], tags.sources["cx_track_number"] = number, FILE_NAME

    def _unreadable(self, stored: str, why: str) -> None:
        self._fail(stored, why)
        if row := self.known.get(stored):
            with self.database:
                self.database.execute(
                    "UPDATE cx_recording SET read_error = ? WHERE recording_id = ?",
                    (why, row.recording_id),
                )

    def _judged(self, items: Sequence[Item]) -> dict[tuple[str, str], str | None]:
        """Whose the albums are that new files join, as their songs that are there already say."""
        again = {row.recording_id for item in items if (row := self.known.get(item.place))}
        wanted = {
            (item.folder, names.key(item.tags.values["cx_album"]))
            for item in items
            if "cx_album" in item.tags.values
        }
        if not wanted:
            return {}
        said: dict[tuple[str, str], set[str | None]] = defaultdict(set)
        for number, path, album, many, name in self.database.execute(
            "SELECT recording_id, file_path, album_key, of_many_artists, name FROM cx_recording JOIN cx_release USING (release_id)"
            " LEFT JOIN cx_name USING (name_id)"
        ):
            here = (together(PurePosixPath(path).parent), album)
            if here in wanted and number not in again:
                said[here].add(None if many else name or "")
        return {here: next(iter(owners)) for here, owners in said.items() if len(owners) == 1}

    def _sort(self, items: Sequence[Item]) -> None:
        """What was put aside because too little was known of it, and now has a better place; and episodes in the folder of
        what was their show."""
        self.better: dict[int, str] = {}
        self.astray: set[int] = set()
        self.taken = {path.casefold() for path in self.known}
        if self.vault.config.in_place or not self.vault.config.file_unsorted or self.keep_all:
            return
        folders = self.database.execute(
            "SELECT folder, release_key FROM cx_release WHERE folder IS NOT NULL"
        )
        filing = Filing(
            self.vault.purpose,
            self.everyone,
            self.root,
            [(one.casefold(), key) for one, key in folders],
        )
        for item in items:
            waits = filing.waits(item.place)
            if waits or self._is_astray(item):
                known, place = filing.choose(item)
                if known and names.key(PurePosixPath(place).parent.as_posix()) != names.key(
                    PurePosixPath(item.place).parent.as_posix()
                ):
                    self.better[id(item)] = place
                    if not waits:
                        self.astray.add(id(item))

    def _is_astray(self, item: Item) -> bool:
        """Whether an episode lies in the folder of what was its show, before its tags were corrected or qaudio read them
        otherwise. A folder with any other name is a person's own choice."""
        row, shows = self.known.get(item.place), item.tags.of("show")
        folder, inside, _ = item.place.partition("/")
        if row is None or not shows or not inside:
            return False
        was = self.database.execute(
            "SELECT name FROM cx_recording JOIN cx_name ON name_id = show_id WHERE recording_id = ?",
            (row.recording_id,),
        )

        def called(show: str) -> str:
            return names.key(naming.folder(naming.inside(show)))

        here = names.key(folder)
        return here != called(self.everyone.of(shows[0]).shown) and here in {
            called(one) for one in (*item.tags.also, *(name for (name,) in was))
        }

    def _file(self, item: Item, place: str) -> None:
        """Move it there. If qaudio is stopped before its row is written, the next scan knows it by its sound."""
        old, there = self.root / item.place, self.root / place
        put = naming.place(
            old,
            there.parent,
            there.name,
            lambda path: naming.as_stored(path, self.root).casefold() in self.taken,
        )
        self.report.filed.append((item.place, naming.as_stored(put, self.root)))
        if id(item) in self.astray:
            self.report.regrouped.append(self.report.filed[-1])
        self.log.add(source=item.place, action="filed", destination=self.report.filed[-1][1])
        item.place = self.report.filed[-1][1]
        naming.tidy(old.parent, self.root)

    # --- writing ---

    def _note_gone(self, there: set[str], unseen: Sequence[str]) -> None:
        """Files not at their path: one that turns up elsewhere may be one of them. What is in a folder that
        could not be opened is not known."""
        if self.only_marked:
            there = set(self.known)
        self.gone: dict[int, _Row] = {
            row.recording_id: row for path, row in self.known.items()
            if path not in there and not any(path.startswith(f"{one}/") for one in unseen)
        }  # fmt: skip
        self.gone_by_sound: dict[str, list[_Row]] = defaultdict(list)
        for row in self.gone.values():
            self.gone_by_sound[row.sound].append(row)

    def _was(self, item: Item) -> _Row | None:
        """The recording that a new file is, when it was elsewhere before."""
        assert item.known is not None
        alike = [
            row
            for row in self.gone_by_sound.get(item.known[1], [])
            if row.recording_id in self.gone
        ]
        same = [row for row in alike if PurePosixPath(row.path).name == item.path.name]
        return next(iter(same or alike), None)

    def _write(self, items: Sequence[Item]) -> None:
        for batch in reading.pieces(items, BATCH):
            before = self.import_id
            self.rows.begin()
            try:
                with self.database:
                    for item in batch:
                        self._settle(item)
            except BaseException:
                self.import_id = before  # its row went with the rest
                self.imports.clear()
                self.rows.undo()
                raise
            self.log.flush()

    def _settle(self, item: Item) -> None:
        assert item.known is not None
        sha256, heard = item.known
        row, moment, was_at = self.known.get(item.place), now(), item.place
        if id(item) in self.better:
            self._file(item, self.better[id(item)])
        file = File(item.place, item.size, item.modified, sha256, heard)
        if row is not None:
            if row.missing:
                self._found_again(row)
            if (
                row.current and sha256 == row.sha256 and item.place == was_at
            ):  # only its date is another
                self.database.execute(
                    "UPDATE cx_recording SET file_modified_at = ?, last_seen_at = ? WHERE recording_id = ?",
                    (rows.modified_at(item.modified), moment, row.recording_id),
                )
                return
            self.rows.replace(row.recording_id, item, file, moment)
            self.changed.add(row.recording_id)
            if sha256 == row.sha256:
                self._tell(self.report.again, "read again", was_at)
            else:
                self._tell(self.report.changed, "changed", was_at)
            return
        was = self._was(item)
        if was is not None:
            del self.gone[was.recording_id]
            self.rows.replace(was.recording_id, item, file, moment)
            self.changed.add(was.recording_id)
            self.report.moved.append((was.path, item.place))
            self.log.add(source=was.path, action="moved", destination=item.place)
            return
        if was_in := self.before and self.before.sounds.get(heard):
            file = replace(
                file, converted_from=was_in.get("was"), source_sound_sha256=was_in.get("was_sound")
            )
            with_it = self._import_of(was_in.get("import"))
            number = self.rows.add(item, file, with_it, moment, added=was_in.get("added"))
        else:
            if self.import_id is None:
                first = self.vault.config.in_place and not self.known
                self.import_id = rows.new_import(
                    self.database, "in place" if first else "scan", None, moment
                )
            number = self.rows.add(item, file, self.import_id, moment)
        self.changed.add(number)
        self._tell(self.report.added, "added", item.place)

    def _import_of(self, number: str | None) -> int | None:
        """The row of an import that the database there was had."""
        assert self.before is not None
        said = self.before.imports.get(number or "")
        if number is None or said is None:
            return None
        if number not in self.imports:
            came = sum(one.get("import") == number for one in self.before.sounds.values())
            self.imports[number] = (
                self.database.execute(
                    "INSERT INTO cx_import (import_uuid, started_at, finished_at, how, source, recordings_added) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        number,
                        said["started"],
                        said.get("finished"),
                        said["how"],
                        said.get("source"),
                        came,
                    ),
                ).lastrowid
                or 0
            )
        return self.imports[number]

    def _found_again(self, row: _Row) -> None:
        self.database.execute(
            "UPDATE cx_recording SET missing_since = NULL, last_seen_at = ? WHERE recording_id = ?",
            (now(), row.recording_id),
        )
        self.changed.add(row.recording_id)
        self._tell(self.report.found_again, "found again", row.path)

    def _mark_missing(self) -> None:
        """Never forgotten: a disk may only be unplugged. It was last seen by the scan before."""
        seen = self.database.execute("SELECT max(started_at) FROM cx_scan_history").fetchone()[0]
        with self.database:
            for row in self.gone.values():
                if not row.missing:
                    self.database.execute(
                        "UPDATE cx_recording SET missing_since = ?, last_seen_at = max(last_seen_at, ?) WHERE recording_id = ?",
                        (now(), seen or "", row.recording_id),
                    )
                    self.changed.add(row.recording_id)
                    self._tell(self.report.missing, "missing", row.path)

    def _tell(self, to: list[str], action: str, path: str) -> None:
        to.append(path)
        self.log.add(source=path, action=action)

    def _fail(self, path: str, why: str) -> None:
        self.report.failed.append((path, why))
        self.log.add(source=path, outcome="failed", reason=why)

    def _end(self, started: str, settle: bool) -> None:
        said, ended = self.report, now()
        with self.database:
            if self.changed or settle:
                self.rows.settle()
            if self.import_id is not None:
                self.database.execute(
                    "UPDATE cx_import SET finished_at = ?, recordings_added = ? WHERE import_id = ?",
                    (ended, len(said.added), self.import_id),
                )
            if not self.only_marked:
                self.database.execute(
                    "INSERT INTO cx_scan_history (started_at, finished_at, import_id, recordings_added, recordings_changed, recordings_moved,"
                    " recordings_missing, recordings_found_again, files_failed) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (started, None if said.stopped else ended, self.import_id, len(said.added), len(said.changed), len(said.moved) + len(said.filed),
                     len(said.missing), len(said.found_again), len(said.failed)),
                )  # fmt: skip
        arrivals.keep(self.database, self.vault.folder)
        self.log.close()
        said.log = self.log.path


def _stats(paths: Sequence[Path]) -> list[os.stat_result | None]:
    done: list[os.stat_result | None] = []
    for path in paths:
        try:
            done.append(path.stat())
        except OSError:
            done.append(None)
    return done
