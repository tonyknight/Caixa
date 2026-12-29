"""Keeping a vault in step with its files (Rules, section 12). A folder used where it lies is taken in this way too: nothing in it is
moved, renamed or changed."""

from __future__ import annotations

import json
import os
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Sequence

from qvideo import (
    answers,
    arrivals,
    called,
    describe,
    follow,
    index,
    metadata,
    names,
    naming,
    playlists,
    reading,
    rows,
)
from qvideo import source as sources
from qvideo.arrivals import Arrivals
from qvideo.database import now
from qvideo.errors import QvideoError
from qvideo.everyone import Everyone
from qvideo.filing import Filing, Item
from qvideo.known import know
from qvideo.log import Log
from qvideo.parallel import Workers
from qvideo.reading import Cancelled, How, Progress, never
from qvideo.rows import File, Rows
from qvideo.source import Candidate
from qvideo.vault import Vault

STATS = 200  # files a worker looks up at a time
BATCH = 200  # videos in one transaction
NO_VIDEO = "no video"


@dataclass
class Report:
    """What a scan found."""

    added: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    again: list[str] = field(default_factory=list)  # as they were, but read otherwise now
    moved: list[tuple[str, str]] = field(default_factory=list)  # from, and to
    filed: list[tuple[str, str]] = field(default_factory=list)  # out of `Unsorted` or `Undated`
    missing: list[str] = field(default_factory=list)
    found_again: list[str] = field(default_factory=list)
    left: list[tuple[str, str]] = field(default_factory=list)  # and why
    failed: list[tuple[str, str]] = field(default_factory=list)
    playlists: playlists.Report = field(default_factory=playlists.Report)
    texts: describe.Report = field(default_factory=describe.Report)
    answered: bool = False  # other answers about names and tags were followed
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
            or self.playlists
            or self.texts.written
            or self.answered
        )


@dataclass
class _Row:
    video_id: int
    path: str
    size: int
    modified: str
    sha256: str
    film: str
    beside: str  # as JSON
    stamp: str
    missing: bool
    current: bool  # read by this version of the reader
    came_as: str
    failed: bool  # it could not be read the last time


@dataclass(frozen=True)
class _Left:
    size: int
    modified: str
    reason: str


def scan(
    vault: Vault,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Report:
    """Find what is new, changed, moved, gone or back again in a vault's folder."""
    followed = follow.follow(vault)
    with index.keeping(vault) as changes:
        scanning = _Scan(vault, changes.videos)
        report = scanning.run(workers, progress, cancelled, settle=changes.whole or followed)
        report.answered = followed
        report.playlists = playlists.keep(vault)
        if not report.stopped:
            with Workers(workers) as pool:
                report.texts = describe.follow(vault, pool, scanning.abouts)
        return report


def again(vault: Vault, *, workers: int | None = None) -> Report:
    """Read only those files again that are marked: something else is said of them now."""
    with index.keeping(vault) as changes:
        return _Scan(vault, changes.videos, only_marked=True).run(workers, None, never, settle=True)


def heed(vault: Vault, *, workers: int | None = None) -> bool:
    """Follow what was answered about names and tags, when it is something else than the last time; nothing else is looked at."""
    changed = follow.follow(vault)
    if changed:
        again(vault, workers=workers)
    return changed


def anew(
    vault: Vault,
    before: Arrivals,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Report:
    """Fill an empty database. `before`: when and how each video came in, as far as it is written."""
    return _Scan(vault, set(), before=before).run(workers, progress, cancelled, settle=True)


class _Scan:
    def __init__(
        self,
        vault: Vault,
        changed: set[int],
        only_marked: bool = False,
        before: Arrivals | None = None,
    ) -> None:
        self.only_marked, self.before = only_marked, before
        self.abouts: list[Path] = []  # the texts about someone that it came by
        self.imports: dict[str, int] = {}  # those of the database there was, by their number
        self.vault, self.root, self.database, self.changed = (
            vault,
            vault.root,
            vault.database,
            changed,
        )
        self.report = Report()
        self.answers = answers.read(vault.folder / answers.FILE)
        self.everyone = Everyone(self.database, self.answers)
        self.rows = Rows(self.database, self.everyone, vault.root)
        self.filing = Filing(vault.purpose, self.everyone, vault.root)
        self.known = {
            path: _Row(
                video_id,
                path,
                size,
                modified,
                sha256,
                film,
                beside,
                stamp,
                bool(missing),
                reader == metadata.VERSION,
                came_as,
                failed is not None,
            )
            for video_id, path, size, modified, sha256, film, beside, stamp, missing, reader, came_as, failed in self.database.execute(
                "SELECT video_id, file_path, file_size_bytes, file_modified_at, file_sha256, film_sha256, beside, beside_stamp,"
                " missing_since IS NOT NULL, reader_version, came_as, read_error FROM cx_video"
            )
        }
        self.left = {
            path: _Left(size, modified, reason)
            for path, size, modified, reason in self.database.execute(
                "SELECT file_path, file_size_bytes, file_modified_at, reason FROM cx_left WHERE reader_version = ?", (metadata.VERSION,)
            )
        }  # fmt: skip
        self.leaving: dict[str, _Left] = {}
        self.import_id: int | None = None

    def run(
        self, workers: int | None, progress: Progress | None, cancelled: Cancelled, settle: bool
    ) -> Report:
        reading.check(self.vault.purpose.centre)
        started = now()
        self.log = Log(self.vault.logs, "scan" if self.before is None else "rebuild")
        found = sources.look(self.root)
        self._be_sure(found)
        self.abouts = found.abouts
        if self.only_marked:
            marked = set(follow.marked(self.vault))
            found.files = [one for one in found.files if self._stored(one.path) in marked]
        for path, why in found.failed:
            self._fail(self._stored(path), why)
        try:
            with Workers(workers) as self.workers:
                self.workers.expect(len(found.files))
                there, wanted = self._compare(found.files)
                unseen = [self._stored(path) for path, _why in found.failed]
                self._note_gone(there, unseen)
                items = self._read(wanted, progress, cancelled)
                if not self.report.stopped:
                    self._sort(items)
                    self._write(items)
                    self._mark_missing()
                    self._keep_left(there, unseen)
        finally:
            self._end(started, settle)
        return self.report

    def _be_sure(self, found: sources.Found) -> None:
        """A folder that cannot be read, or has nothing in it, is no reason to call everything missing."""
        there = sum(not row.missing for row in self.known.values()) or len(
            self.before.films if self.before else ()
        )
        for path, why in found.failed:
            if path == self.root or path.parent == self.root:
                raise QvideoError(f"{path} cannot be read: {why}. Nothing was changed.")
        if there and not found.files:
            raise QvideoError(
                f"Nothing was found in {self.root}, where {there:,} videos should be. Is its disk there? Nothing was changed."
            )

    # --- comparing ---

    def _stored(self, path: Path) -> str:
        """A path as the database writes it. On a disk that tells `é` written in two ways apart, it stays as
        the disk has it, or nothing could open it."""
        raw = path.relative_to(self.root).as_posix()
        plain = raw if raw.isascii() else unicodedata.normalize("NFC", raw)
        return plain if plain == raw or (self.root / plain).exists() else raw

    def _compare(self, files: Sequence[Candidate]) -> tuple[set[str], list[Candidate]]:
        """The files that are there, and those that are not as the database has them."""
        there: set[str] = set()
        wanted: list[Candidate] = []
        back: list[_Row] = []
        for piece, stats in self.workers.in_order(
            lambda some: (some, _stats(self.root, some)), reading.pieces(files, STATS)
        ):
            for one, stat in zip(piece, stats):
                if stat is None:
                    continue  # gone while we looked
                stored, (size, modified, stamp) = self._stored(one.path), stat
                there.add(stored)
                row = self.known.get(stored)
                if row is None:
                    if not self._is_left(stored, one, size, modified):
                        wanted.append(one)
                elif (row.size, row.modified, row.stamp) != (size, modified, stamp) or not row.current or (
                    json.loads(row.beside) != [self._stored(path) for path in one.beside]
                ):  # fmt: skip
                    wanted.append(one)
                elif row.missing:
                    back.append(row)
        with self.database:
            for row in back:
                self._found_again(row)
        return there, wanted

    def _is_left(self, stored: str, one: Candidate, size: int, modified: str) -> bool:
        """Whether it was looked into before, and left for a reason that still holds."""
        said = self.left.get(stored)
        if said is None or (said.size, said.modified) != (size, modified):
            return False
        if said.reason.startswith(reading.CLIP) and not one.photos:
            return False
        self._leave(stored, said)
        return True

    def _leave(self, stored: str, said: _Left) -> None:
        self.leaving[stored] = said
        if said.reason != NO_VIDEO:
            self.report.left.append((stored, said.reason))

    def _note_gone(self, there: set[str], unseen: Sequence[str]) -> None:
        """Files not at their path: one that turns up elsewhere may be one of them. What is in a folder that
        could not be opened is not known."""
        if self.only_marked:
            there = set(self.known)
        self.gone: dict[int, _Row] = {
            row.video_id: row for path, row in self.known.items()
            if path not in there and not _is_in(path, unseen)
        }  # fmt: skip
        self.gone_by_film: dict[str, list[_Row]] = defaultdict(list)
        self.gone_by_file: dict[tuple[int, str], list[_Row]] = defaultdict(list)
        for row in self.gone.values():
            self.gone_by_film[row.film].append(row)
            self.gone_by_file[row.size, row.modified].append(row)

    # --- reading ---

    def _read(
        self, files: Sequence[Candidate], progress: Progress | None, cancelled: Cancelled
    ) -> list[Item]:
        """The files that are new or changed, with what is known of them, and their fingerprints."""
        items: list[Item] = []
        seen = 0
        how = How(self.vault.purpose.centre, self.vault.config.time_zone, self.root.parent, self.answers, scan=True)  # fmt: skip
        for one, found in zip(files, reading.read(self.workers, files, how, progress, cancelled)):
            seen += 1
            stored = self._stored(one.path)
            if found.why:
                self._unreadable(stored, found.why)
            elif found.item is None:
                self._look_away(stored, one.path, found.left or NO_VIDEO)
            else:
                found.item.place = stored
                items.append(found.item)
        known: list[Item] = []
        done = seen == len(files)
        if done:
            unread: list[Item] = []
            for item in items:
                self._as_before(item)
                (unread if item.prints is None else known).append(item)
            seen = 0
            for item, said in reading.fingerprints(self.workers, unread, progress, cancelled):
                seen += 1
                if isinstance(said, str):
                    self._unreadable(item.place, said)
                else:
                    item.prints = said
                    known.append(item)
            done = seen == len(unread)
        self.report.stopped = not done or cancelled()
        return sorted(known, key=lambda item: sources.natural(item.place))

    @staticmethod
    def _only(alike: Sequence[_Row] | None) -> _Row | None:
        return alike[0] if alike and len(alike) == 1 else None

    def _as_before(self, item: Item) -> None:
        """A file that is new here, with the size and the time of one that is not where it was, is that one: it need not be read whole."""
        if item.place in self.known:
            return
        row = self._only(self.gone_by_file.get((item.size, rows.modified_at(item.modified))))
        if row is not None and row.sha256:
            item.prints = (row.sha256, row.film)

    def _unreadable(self, stored: str, why: str) -> None:
        self._fail(stored, why)
        if row := self.known.get(stored):
            with self.database:
                self.database.execute(
                    "UPDATE cx_video SET read_error = ? WHERE video_id = ?", (why, row.video_id)
                )

    def _look_away(self, stored: str, path: Path, reason: str) -> None:
        try:
            stat = path.stat()
        except OSError:
            return
        self._leave(stored, _Left(stat.st_size, rows.modified_at(stat.st_mtime_ns), reason))
        if reason != NO_VIDEO:
            self.log.add(source=stored, outcome="skipped", reason=reason)

    # --- where they lie ---

    def _came_as(self, item: Item) -> str | None:
        """Where a video was before it came into the vault, or when it was put there."""
        assert item.prints is not None
        if row := self.known.get(item.place) or self._was(item):
            return row.came_as
        said = self.before and self.before.films.get(item.prints[1])
        return str(said["came_as"]) if said and said.get("came_as") else None

    def _know(self, item: Item) -> None:
        """What is known of it, with where it came from; and what is, when the folder it lies in counts too."""
        came_as = self._came_as(item)
        if came_as is None or came_as == item.came_as or item.written is None:
            return
        centre, came, lies = self.vault.purpose.centre, PurePosixPath(came_as).parts, PurePosixPath(item.place).parts  # fmt: skip
        stem = called.as_it_came(item.path.stem, PurePosixPath(came[-1]).stem)
        folders = came[-2::-1]
        item.came_as = came_as
        item.known = know(centre, stem, item.written, folders, self.answers)
        if lies[:-1] != came[1:-1]:
            here = know(centre, stem, item.written, [*lies[-2::-1], *folders], self.answers)
            item.here = here if here != item.known else None

    def _sort(self, items: Sequence[Item]) -> None:
        """Whether the folder in which a file lies says something, and which files have a better place now."""
        self.better: dict[int, str] = {}
        self.taken = {path.casefold() for path in self.known}
        for item in items:
            self._know(item)
        self.everyone.count(one.name for item in items for one in item.known.credits)
        for item in items:
            if item.here is not None:
                lies = PurePosixPath(item.place).parent.as_posix()
                its = PurePosixPath(self.filing.place(item)).parent.as_posix()
                if self.vault.config.in_place or names.key(lies) != names.key(its):
                    item.known = item.here  # (its owner put it there, and not qvideo)
                    self.everyone.count(one.name for one in item.known.credits)
        if self.vault.config.in_place or not self.vault.config.file_unsorted:
            return
        if self.only_marked or self.before is not None:
            return
        for item in items:
            if self.filing.waits(item.place):
                known, place = self.filing.choose(item)
                if known and names.key(PurePosixPath(place).parent.as_posix()) != names.key(PurePosixPath(item.place).parent.as_posix()):  # fmt: skip
                    self.better[id(item)] = place

    def _file(self, item: Item, place: str) -> None:
        """Move it there, with what lies beside it. If qvideo is stopped before its row is written, the next scan knows it by its size and time."""
        old, there = self.root / item.place, self.root / place
        behind = [naming.behind(item.path, path) for path in item.beside]
        put = naming.place(
            old, there.parent, there.name,
            lambda path: naming.as_stored(path, self.root).casefold() in self.taken
            or any(os.path.lexists(naming.beside(path, end)) for end in behind),
        )  # fmt: skip
        beside = []
        for path, end in zip(item.beside, behind):
            target = naming.beside(put, end)
            try:
                naming.put(path, target)
                beside.append(target)
            except OSError as error:
                self._fail(self._stored(path), error.strerror or str(error))
        stored = naming.as_stored(put, self.root)
        self.report.filed.append((item.place, stored))
        self.log.add(source=item.place, action="filed", destination=stored)
        item.place, item.path, item.beside = stored, put, beside
        naming.tidy(old.parent, self.root)

    # --- writing ---

    def _was(self, item: Item) -> _Row | None:
        """The video that a new file is, when it was elsewhere before."""
        assert item.prints is not None
        alike = [row for row in self.gone_by_film.get(item.prints[1], []) if row.video_id in self.gone]  # fmt: skip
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
        assert item.prints is not None
        sha256, film = item.prints
        row, moment, was_at = self.known.get(item.place), now(), item.place
        if id(item) in self.better:
            self._file(item, self.better[id(item)])
        file = File(item.place, item.size, item.modified, sha256, film, [self._stored(path) for path in item.beside])  # fmt: skip
        if row is not None:
            if row.missing:
                self._found_again(row)
            if row.current and not row.failed and sha256 == row.sha256 and item.place == was_at and self._beside_same(row, file):  # fmt: skip
                self.database.execute(  # only its date is another
                    "UPDATE cx_video SET file_modified_at = ?, last_seen_at = ? WHERE video_id = ?",
                    (rows.modified_at(item.modified), moment, row.video_id),
                )
                return
            self.rows.replace(row.video_id, item, file, moment)
            self.changed.add(row.video_id)
            if sha256 == row.sha256 and self._beside_same(row, file):
                self._tell(self.report.again, "read again", was_at)
            else:
                self._tell(self.report.changed, "changed", was_at)
            return
        was = self._was(item)
        if was is not None:
            del self.gone[was.video_id]
            self.rows.replace(was.video_id, item, file, moment)
            self.changed.add(was.video_id)
            self.report.moved.append((was.path, item.place))
            self.log.add(source=was.path, action="moved", destination=item.place)
            return
        if was_in := self.before and self.before.films.get(film):
            number = self.rows.add(item, file, self._import_of(was_in.get("import")), moment, added=was_in.get("added"))  # fmt: skip
        else:
            if self.import_id is None:
                first = self.vault.config.in_place and not self.known
                self.import_id = rows.new_import(
                    self.database, "in place" if first else "scan", None, moment
                )
            number = self.rows.add(item, file, self.import_id, moment)
        self.changed.add(number)
        self._tell(self.report.added, "added", item.place)

    def _beside_same(self, row: _Row, file: File) -> bool:
        return row.stamp == rows.stamp(self.root, file.beside) and json.loads(row.beside) == list(file.beside)  # fmt: skip

    def _import_of(self, number: str | None) -> int | None:
        """The row of an import that the database there was had."""
        assert self.before is not None
        said = self.before.imports.get(number or "")
        if number is None or said is None:
            return None
        if number not in self.imports:
            came = sum(one.get("import") == number for one in self.before.films.values())
            added = self.database.execute(
                "INSERT INTO cx_import (import_uuid, started_at, finished_at, how, source, videos_added) VALUES (?, ?, ?, ?, ?, ?)",
                (number, said["started"], said.get("finished"), said["how"], said.get("source"), came),
            )  # fmt: skip
            self.imports[number] = added.lastrowid or 0
        return self.imports[number]

    def _found_again(self, row: _Row) -> None:
        self.database.execute(
            "UPDATE cx_video SET missing_since = NULL, last_seen_at = ? WHERE video_id = ?",
            (now(), row.video_id),
        )
        self.changed.add(row.video_id)
        self._tell(self.report.found_again, "found again", row.path)

    def _mark_missing(self) -> None:
        """Never forgotten: a disk may only be unplugged. It was last seen by the scan before."""
        [(seen,)] = self.database.execute("SELECT max(started_at) FROM cx_scan_history")
        with self.database:
            for row in self.gone.values():
                if not row.missing:
                    self.database.execute(
                        "UPDATE cx_video SET missing_since = ?, last_seen_at = max(last_seen_at, ?) WHERE video_id = ?",
                        (now(), seen or "", row.video_id),
                    )
                    self.changed.add(row.video_id)
                    self._tell(self.report.missing, "missing", row.path)

    def _keep_left(self, there: set[str], unseen: Sequence[str]) -> None:
        """What was looked into and left, for the next time."""
        if self.only_marked:
            return
        kept = {path: said for path, said in self.left.items() if _is_in(path, unseen)} | self.leaving  # fmt: skip
        if kept == self.left:
            return
        with self.database:
            self.database.execute("DELETE FROM cx_left")
            self.database.executemany(
                "INSERT INTO cx_left VALUES (?, ?, ?, ?, ?)",
                [(path, said.size, said.modified, metadata.VERSION, said.reason) for path, said in kept.items()],
            )  # fmt: skip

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
                self.changed |= self.rows.settle()
            if self.import_id is not None:
                self.database.execute(
                    "UPDATE cx_import SET finished_at = ?, videos_added = ? WHERE import_id = ?",
                    (ended, len(said.added), self.import_id),
                )
            if not self.only_marked:
                self.database.execute(
                    "INSERT INTO cx_scan_history (started_at, finished_at, import_id, videos_added, videos_changed, videos_moved,"
                    " videos_missing, videos_found_again, files_failed) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (started, None if said.stopped else ended, self.import_id, len(said.added), len(said.changed), len(said.moved) + len(said.filed),
                     len(said.missing), len(said.found_again), len(said.failed)),
                )  # fmt: skip
        arrivals.keep(self.database, self.vault.folder)
        self.log.close()
        said.log = self.log.path


def _is_in(path: str, folders: Sequence[str]) -> bool:
    return any(path.startswith(f"{one}/") for one in folders)


def _stats(root: Path, files: Sequence[Candidate]) -> list[tuple[int, str, str] | None]:
    """The size and the time of each, and the same of what lies beside it."""
    done: list[tuple[int, str, str] | None] = []
    for one in files:
        try:
            stat = one.path.stat()
            beside = [path.relative_to(root).as_posix() for path in one.beside]
            done.append(
                (stat.st_size, rows.modified_at(stat.st_mtime_ns), rows.stamp(root, beside))
            )
        except OSError:
            done.append(None)
    return done
