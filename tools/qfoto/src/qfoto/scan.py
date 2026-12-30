"""Keeping a library in step with its files (Rules, section 6).

Files are compared with the database by path, size and time, so that only what changed is opened. A
photo is never forgotten: one that is not there is marked missing. Nothing in the Master Folder is
changed, but for one thing: a photo in `Undated` that has gained a date is filed under it.
"""

from __future__ import annotations

import csv
import os
import re
import shutil
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path
from typing import Callable, Collection, Iterable, Iterator, NamedTuple

from qfoto import albums, faces, index, live, metadata, naming, originals, rows, thumbnails
from qfoto.database import now
from qfoto.config import Config
from qfoto.exiftool import Exiftool, find
from qfoto.intake import NO_VIDEOS, hash_of
from qfoto.kinds import RAW, Kind, kind_of
from qfoto.library import Library
from qfoto.log import Log
from qfoto.metadata import VERSION, Reading, Tags
from qfoto.parallel import Workers
from qfoto.source import PACKAGES, PAIRED, no_kind, package

BATCH = 8
OUR_PAGES = {"index.html", "qfoto.html"}

Progress = Callable[[int, int, str], None]


@dataclass
class Report:
    """What a scan found and did. Paths are from the Master Folder."""

    added: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    moved: list[tuple[str, str]] = field(default_factory=list)  # by someone: from, to
    filed: list[tuple[str, str]] = field(default_factory=list)  # by this scan: from, to
    missing: list[str] = field(default_factory=list)  # not there any more
    found_again: list[str] = field(default_factory=list)
    left: list[tuple[str, str]] = field(default_factory=list)  # not taken up, and why
    failed: list[tuple[str, str]] = field(default_factory=list)
    drawn: thumbnails.Report = field(default_factory=thumbnails.Report)
    waiting: int = 0  # of the photos of albums, those a rebuild did not find
    log: Path | None = None
    stopped: bool = False


class _Row(NamedTuple):
    """What the database knows of a photo's file."""

    photo_id: int
    path: str
    size: int
    modified: str
    sha256: str
    original: str
    missing: bool
    to_read: bool


class _File(NamedTuple):
    path: Path
    stored: str  # as the database writes it
    size: int
    modified: str


@dataclass
class _Task:
    """A file to look at more closely."""

    file: _File
    row: _Row | None
    sidecars: list[_File]
    read: bool  # also when the file itself is as it was


@dataclass
class _Looked:
    task: _Task
    kind: Kind | None = None
    sha256: str = ""
    reading: Reading | None = None
    sidecars: list[tuple[str, str]] = field(default_factory=list)
    problem: str = ""
    left: str = ""


def scan(
    library: Library,
    *,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Report:
    """Bring the database, thumbnails, faces and gallery in step with the files."""
    find()
    with index.keeping(library) as changes:
        one = Scan(library, workers, cancelled, filing=library.config.file_undated)
        one.run(progress)
        changes.photos.update(one.touched)
        albums.follow(library, one.touched)
        if one.touched:
            originals.save(library)
            live.save(library)
        draw(library, one.report, one.touched, workers, progress, cancelled)
    return one.report


def draw(
    library: Library,
    report: Report,
    touched: set[int],
    workers: int | None,
    progress: Progress | None,
    cancelled: Callable[[], bool],
) -> None:
    """Make the thumbnails and faces that are not there, and remove those of no photo."""
    if report.stopped:
        return
    report.drawn = thumbnails.refresh(
        library, workers=workers, progress=progress, cancelled=cancelled
    )
    touched.update(report.drawn.photos)
    report.stopped = report.drawn.stopped
    if not report.stopped:
        faces.refresh(library, workers=workers, progress=progress, cancelled=cancelled)
        thumbnails.tidy(library)


class Scan:
    """Comparing the files with the database, and bringing the database in step."""

    def __init__(
        self,
        library: Library,
        workers: int | None,
        cancelled: Callable[[], bool],
        *,
        what: str = "scan",
        filing: bool = False,
        known: originals.Originals | None = None,
        clips: Collection[str] = (),
    ) -> None:
        self.originals = known or originals.Originals([])
        self.clips = set(clips)  # the original fingerprints of videos that are known to be some
        self.videos: list[_Looked] = []  # new ones, of a library that takes in only clips
        self.filing = filing
        self.library = library
        self.root = library.root
        self.config = library.config
        self.database = library.database
        self.cancelled = cancelled
        self.workers = workers
        self.report = Report()
        self.touched: set[int] = set()  # photos whose rows changed
        self.log = Log(library.logs, what)
        self.import_id: int | None = None
        self.unseen: list[str] = []  # folders that could not be opened

    def run(self, progress: Progress | None = None) -> None:
        started = now()
        # Videos that an earlier qfoto filed by a clock that was never set: when that says they were taken.
        self.clocks = {
            photo_id: rows.date_of(self.database, photo_id)
            for (photo_id,) in self.database.execute(
                "SELECT photo_id FROM cx_photo JOIN cx_value_source USING (photo_id)"
                " WHERE cx_date_taken < ? AND media_kind = 'video' AND field = 'cx_date_taken' AND source_tag = ?",
                (str(metadata.CLOCK_BEGINS + 1), metadata.CLOCK),
            ).fetchall()
        }
        self.known = {
            path: _Row(
                photo_id, path, size, modified, sha256, original, bool(missing),
                bool(pending) or photo_id in self.clocks,
            )  # fmt: skip
            for photo_id, path, size, modified, sha256, original, missing, pending in self.database.execute(
                "SELECT photo_id, file_path, file_size_bytes, file_modified_at, file_sha256,"
                " original_sha256, missing_since IS NOT NULL,"
                f" metadata_status = 'pending' OR metadata_reader_version < {VERSION}"
                " FROM cx_photo JOIN cx_photo_status USING (photo_id)"
            )
        }
        self.beside: dict[str, tuple[int, str]] = {}  # the size and time of each sidecar
        self.sidecars_of: dict[int, list[str]] = defaultdict(list)
        for path, photo_id, size, modified in self.database.execute(
            "SELECT file_path, photo_id, file_size_bytes, file_modified_at FROM cx_sidecar"
        ):
            self.beside[path] = (size, modified)
            self.sidecars_of[photo_id].append(path)
        try:
            with Workers(self.workers) as self.pool:
                tasks, there = self._compare()
                gone = [
                    row
                    for path, row in self.known.items()
                    if path not in there and not self._is_unseen(path)
                ]
                self._note_gone(gone)
                done = 0
                self.pool.expect(len(tasks))
                for looked in self.pool.in_order(
                    lambda some: self.pool.do(_look, some, self.config),
                    _some(tasks),
                    self.cancelled,
                ):
                    self._settle_all(looked)
                    done += len(looked)
                    self.log.flush()
                    if progress is not None:
                        progress(done, len(tasks), looked[-1].task.file.stored)
                self.report.stopped = done < len(tasks)
            if not self.report.stopped:
                with self.database:
                    self._settle_videos()
                    self._mark_missing()
                if self.filing:
                    self._file_undated()
                    self._file_by_no_clock()
                if self.touched:
                    with self.database:
                        rows.sweep(self.database)
                self.touched |= live.tie(
                    self.library, self.touched, workers=self.workers, cancelled=self.cancelled
                )
        finally:
            with self.database:
                self._remember(started)
            self.log.close()
            self.report.log = self.log.path

    # --- comparing ---

    def _compare(self) -> tuple[list[_Task], set[str]]:
        """Every file that is not as the database has it, and the paths of the photos there."""
        tasks: list[_Task] = []
        there: set[str] = set()
        waiting = [self.root]
        while waiting:
            below: list[Path] = []
            for folder in self.pool.in_order(self._list, waiting):
                below += folder.folders
                self.report.left += folder.left
                if folder.error:
                    stored = self._stored(folder.path)
                    self.unseen.append(stored)
                    self._fail(stored, folder.error)
                self._compare_folder(folder.files, tasks, there)
            waiting = below
        return tasks, there

    def _is_unseen(self, path: str) -> bool:
        """In a folder that could not be opened: whether it is there is not known."""
        return any(one == "." or path.startswith(f"{one}/") for one in self.unseen)

    def _list(self, path: Path) -> _Folder:
        listed = _Folder(path)
        within = "" if path == self.root else f"{path.relative_to(self.root).as_posix()}/"
        try:
            with os.scandir(path) as entries:
                for entry in sorted(entries, key=lambda one: one.name):
                    if entry.name.startswith("."):
                        continue
                    file = path / entry.name
                    if entry.is_dir():
                        if file.suffix.lower() in PACKAGES:
                            listed.left.append((self._stored(file), package(file)))
                        elif not entry.is_symlink():
                            listed.folders.append(file)
                    elif entry.is_file() and not (path == self.root and entry.name in OUR_PAGES):
                        stat = entry.stat()
                        stored = within + entry.name
                        stored = stored if stored.isascii() else self._stored(file)
                        listed.files.append(
                            _File(file, stored, stat.st_size, rows.modified_at(stat))
                        )
        except OSError as error:
            listed.error = error.strerror or str(error)
        return listed

    def _stored(self, path: Path) -> str:
        """A path as the database writes it. On a disk that tells `é` written in two ways apart, it
        stays as the disk has it, or nothing could open it."""
        raw = path.relative_to(self.root).as_posix()
        plain = unicodedata.normalize("NFC", raw)
        return plain if plain == raw or (self.root / plain).exists() else raw

    def _compare_folder(self, files: list[_File], tasks: list[_Task], there: set[str]) -> None:
        photos = [one for one in files if one.path.suffix.lower() != ".xmp"]
        beside: dict[str, list[_File]] = defaultdict(list)  # by the name they are for
        for one in files:
            if one.path.suffix.lower() == ".xmp":
                beside[one.path.stem.lower()].append(one)
        jpegs = {
            one.path.stem.lower() for one in photos if one.path.suffix.lower() in (".jpg", ".jpeg")
        }
        for one in photos:
            row = self.known.get(one.stored)
            if row is None and one.path.suffix.lower().lstrip(".") in RAW:
                if one.path.stem.lower() in jpegs:
                    self.report.left.append((one.stored, PAIRED))
                    continue
            own = beside.get(one.path.name.lower(), []) + beside.get(one.path.stem.lower(), [])
            if row is None:
                tasks.append(_Task(one, None, own, True))
                continue
            there.add(one.stored)
            read = row.to_read or self._sidecars_changed(row, own)
            if read or (one.size, one.modified) != (row.size, row.modified):
                tasks.append(_Task(one, row, own, read))
            elif row.missing:
                self._found_again(row)

    def _sidecars_changed(self, row: _Row, own: list[_File]) -> bool:
        here = {one.stored: (one.size, one.modified) for one in own}
        if any(self.beside.get(path) != file for path, file in here.items()):
            return True
        return any(path not in here for path in self.sidecars_of.get(row.photo_id, ()))

    # --- on one thread ---

    def _note_gone(self, gone: list[_Row]) -> None:
        """Photos not at their path: one that turns up elsewhere may be one of them."""
        self.gone = {row.photo_id: row for row in gone}
        self.gone_as: dict[str, list[int]] = defaultdict(list)
        for row in sorted(gone):
            self.gone_as[row.sha256].append(row.photo_id)
            if row.original != row.sha256:
                self.gone_as[row.original].append(row.photo_id)

    def _was(self, looked: _Looked) -> _Row | None:
        """The missing photo that a new file is; first by what it holds, then by its original."""
        assert looked.reading is not None
        for sha256 in (looked.sha256, looked.reading.original):
            alike = [self.gone[n] for n in self.gone_as.get(sha256 or "", []) if n in self.gone]
            if alike:
                same = [row for row in alike if Path(row.path).name == looked.task.file.path.name]
                return (same or alike)[0]
        return None

    def _settle_all(self, looked: list[_Looked]) -> None:
        before = self.import_id
        try:
            with self.database:
                for one in looked:
                    self._settle(one)
        except BaseException:
            self.import_id = before  # its row went with the rest
            raise

    def _settle(self, one: _Looked) -> None:
        file, row = one.task.file, one.task.row
        if one.problem or one.left:
            if row is not None:
                self._fail(file.stored, one.problem or "it is not a photo any more")
                if row.missing:
                    self._found_again(row)
            elif one.problem:
                self._fail(file.stored, one.problem)
            else:
                self.report.left.append((file.stored, one.left))
            return
        if row is None:
            assert one.reading is not None
            if not one.sha256:
                self.videos.append(one)  # (its photo may be yet to come)
                return
            was = self._was(one)
            if was is None:
                self._add(one)
            else:
                self._moved(one, was)
            return
        self._set_file(row.photo_id, one)
        if row.missing:
            self._found_again(row)
        if one.sha256 != row.sha256:
            rows.draw_again(self.database, row.photo_id)
        if one.reading is not None:
            self._read(row.photo_id, one)
            self._tell(self.report.changed, "changed", file.stored)

    def _settle_videos(self) -> None:
        """Of the videos that are new to a library that takes none in: the clips of its photos, and
        those it had already in another place."""
        if not self.videos:
            return
        owners, named = live.owners(self.database), live.by_name(self.database)
        sizes = {row.size for row in self.gone.values()}
        for one in self.videos:
            assert one.reading is not None
            file, says = one.task.file, live.of(one.reading, 0)
            photos = named.get(live.name_of(file.stored), [])
            ours = says.mark in owners or (
                len(photos) == 1 and live.alike(live.said(self.database, photos[0]), says)
            )
            short = self.clips and says.seconds is not None and says.seconds <= live.LONGEST
            if ours or short or file.size in sizes:
                try:
                    one.sha256 = hash_of(file.path)
                except OSError as error:
                    one.problem = error.strerror or str(error)
                ours = ours or self._original(one) in self.clips or self._was(one) is not None
            if not ours and not one.problem:
                one.left = NO_VIDEOS
            self._settle(one)

    def _original(self, one: _Looked) -> str:
        assert one.reading is not None
        said = one.reading.original or self.originals.of(one.sha256, one.task.file.stored)
        return said or one.sha256

    def _add(self, one: _Looked) -> None:
        assert one.kind is not None and one.reading is not None
        moment = now()
        if self.import_id is None:
            self.import_id = rows.new_import(self.database, "scan", None, moment)
        path = one.task.file.stored
        photo_id = rows.add_photo(
            *(self.database, self.root, path, one.kind.media, one.sha256),
            *(self._original(one), one.reading.converted_from),
            *(self.import_id, moment),
        )
        self._read(photo_id, one)
        self._tell(self.report.added, "added", one.task.file.stored)

    def _moved(self, one: _Looked, was: _Row) -> None:
        del self.gone[was.photo_id]
        self._set_file(was.photo_id, one)
        thumbnails.move(self.library, was.photo_id, was.path, one.task.file.stored)
        if one.sha256 != was.sha256:
            rows.draw_again(self.database, was.photo_id)
        self._read(was.photo_id, one)
        self.report.moved.append((was.path, one.task.file.stored))
        self.log.add(source=was.path, action="moved", destination=one.task.file.stored)

    def _set_file(self, photo_id: int, one: _Looked) -> None:
        rows.set_file(self.database, self.root, photo_id, one.task.file.stored, one.sha256, now())

    def _read(self, photo_id: int, one: _Looked) -> None:
        assert one.reading is not None
        rows.set_reading(self.database, photo_id, one.reading, now())
        rows.set_sidecars(self.database, self.root, photo_id, one.sidecars)
        self.touched.add(photo_id)

    def _found_again(self, row: _Row) -> None:
        self.database.execute(
            "UPDATE cx_photo SET missing_since = NULL, last_seen_at = ? WHERE photo_id = ?",
            (now(), row.photo_id),
        )
        self.touched.add(row.photo_id)
        self._tell(self.report.found_again, "found again", row.path)

    def _mark_missing(self) -> None:
        """Never delete: the drive may only be unplugged. It was last seen by the scan before."""
        seen = self.database.execute("SELECT max(started_at) FROM cx_scan_history").fetchone()[0]
        for row in self.gone.values():
            if row.missing:
                continue
            self.database.execute(
                "UPDATE cx_photo SET missing_since = ?, last_seen_at = max(last_seen_at, ?)"
                " WHERE photo_id = ?",
                (now(), seen or "", row.photo_id),
            )
            self.touched.add(row.photo_id)
            self._tell(self.report.missing, "missing", row.path)

    def _tell(self, to: list[str], what: str, path: str) -> None:
        to.append(path)
        self.log.add(source=path, action=what)

    def _fail(self, path: str, why: str) -> None:
        self.report.failed.append((path, why))
        self.log.add(source=path, outcome="failed", reason=why)

    def _remember(self, started: str) -> None:
        said = self.report
        if self.import_id is not None:
            self.database.execute(
                "UPDATE cx_import SET finished_at = ?, photos_added = ? WHERE import_id = ?",
                (now(), len(said.added), self.import_id),
            )
        self.database.execute(
            "INSERT INTO cx_scan_history (started_at, finished_at, import_id, photos_added,"
            " photos_changed, photos_moved, photos_now_missing, photos_found_again, files_ignored,"
            " files_failed) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                *(started, now(), self.import_id, len(said.added), len(said.changed)),
                *(len(said.moved) + len(said.filed), len(said.missing), len(said.found_again)),
                *(len(said.left), len(said.failed)),
            ),
        )

    # --- filing ---

    def _file_undated(self) -> None:
        """Photos in `Undated` that now say when they were taken go where they belong."""
        for photo_id, path, kind, original in self.database.execute(
            "SELECT photo_id, file_path, media_kind, original_sha256 FROM cx_photo"
            " WHERE cx_date_taken IS NOT NULL AND missing_since IS NULL AND trashed_at IS NULL"
            " AND file_path GLOB '*Undated/*' ORDER BY photo_id"
        ).fetchall():
            if not path.startswith(naming.folder(None, self.config, kind) + "/"):
                continue
            try:
                self._file(photo_id, path, kind, original)
            except OSError as error:
                self._fail(path, f"it could not be filed: {error.strerror or error}")

    def _file_by_no_clock(self) -> None:
        """Videos where a clock that was never set had them filed go where they belong, under the name they came with:
        to `Undated`, or by the date that something else gives them."""
        from qfoto.copying import tidy  # (which needs this module itself)

        there: list[tuple[int, str, str, str]] = []
        for photo_id, before in self.clocks.items():
            [(path, kind, original, date)] = self.database.execute(
                "SELECT file_path, media_kind, original_sha256, cx_date_taken FROM cx_photo WHERE photo_id = ?", (photo_id,)
            )  # fmt: skip
            here = (self.root / path).is_file() and path.rpartition("/")[0] == naming.folder(before, self.config, kind)  # fmt: skip
            if here and before is not None and date != before.text:
                there.append((photo_id, path, kind, original))
        names = _came_as(self.library.logs, {path for _, path, _, _ in there})
        for photo_id, path, kind, original in there:
            try:
                self._file(photo_id, path, kind, original, names.get(path, ""))
            except OSError as error:
                self._fail(path, f"it could not be filed: {error.strerror or error}")
        for folder in {(self.root / path).parent for _, path, _, _ in there}:
            tidy(folder, self.root)

    def _file(self, photo_id: int, path: str, kind: str, original: str, called: str = "") -> None:
        old = self.root / path
        date = rows.date_of(self.database, photo_id)
        name = naming.name(date, called or old.name, original, self.config.for_kind(kind)[0])
        folder = self.root / naming.folder(date, self.config, kind)
        beside = self.database.execute(
            "SELECT file_path, file_sha256 FROM cx_sidecar WHERE photo_id = ?", (photo_id,)
        ).fetchall()
        # The sidecars are copied first and removed last: stopped at any moment, the photo has them.
        copied: list[Path] = []
        held: list[tuple[str, str]] = []

        def ready(target: Path) -> bool:
            for sidecar, sha256 in beside:
                whole = Path(sidecar).stem.lower() == old.name.lower()
                to = target.with_name(f"{target.name if whole else target.stem}.xmp")
                if to.exists() and hash_of(to) != sha256:
                    return False
                if not to.exists():
                    folder.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(self.root / sidecar, to)
                    copied.append(to)
                held.append((self._stored(to), sha256))
            return True

        def taken(target: Path) -> bool:
            for one in copied:
                one.unlink()
            copied.clear()
            held.clear()
            return os.path.lexists(target) or not ready(target)

        try:
            place = naming.place(old, folder, name, taken=taken)
        except OSError:
            for one in copied:
                one.unlink(missing_ok=True)
            raise
        stored = naming.as_stored(place, self.root)
        with self.database:
            rows.move_file(self.database, photo_id, stored, now())
            rows.set_sidecars(self.database, self.root, photo_id, held)
            thumbnails.move(self.library, photo_id, path, stored)
        others = {one.stem.lower() for one in old.parent.iterdir() if one.suffix.lower() != ".xmp"}
        for sidecar, _ in beside:
            if Path(sidecar).stem.lower() not in others:  # another photo may use it too
                (self.root / sidecar).unlink(missing_ok=True)
        self.touched.add(photo_id)
        self.report.filed.append((path, stored))
        self.log.add(source=path, action="filed", destination=stored, outcome="transferred")
        self.log.flush()


@dataclass
class _Folder:
    path: Path
    folders: list[Path] = field(default_factory=list)
    files: list[_File] = field(default_factory=list)
    left: list[tuple[str, str]] = field(default_factory=list)
    error: str = ""


def _came_as(logs: Path, places: Collection[str]) -> dict[str, str]:
    """The names that files had when they were brought to these places in the library, as far as the logs are there."""
    names: dict[str, str] = {}
    for path in sorted(logs.glob("*.csv")) if places else ():
        try:
            with path.open(encoding="utf-8", newline="") as file:
                for line in csv.DictReader(file):
                    if line.get("outcome") == "transferred" and line.get("destination") in places:
                        names[line["destination"]] = re.split(r"[/\\]", line["source"])[-1]
        except (OSError, ValueError, csv.Error):
            continue  # (someone has been at it)
    return names


def _some(tasks: Iterable[_Task]) -> Iterator[list[_Task]]:
    remaining = iter(tasks)
    while some := list(islice(remaining, BATCH)):
        yield some


# --- in the workers' processes ---


def _look(tasks: list[_Task], settings: Config, tool: Exiftool) -> list[_Looked]:
    done = [_look_at(task, settings) for task in tasks]
    ready = [one for one in done if one.reading is not None]
    paths = [p for one in ready for p in (one.task.file, *one.task.sidecars)]
    read = iter(tool.read([one.path for one in paths]))
    for one in ready:
        files = [Tags(next(read))] + [Tags(next(read), sidecar=True) for _ in one.task.sidecars]
        assert one.kind is not None
        suffix = one.task.file.path.suffix
        one.reading = metadata.read(files, one.kind.media, settings.time_zone, suffix)
    return done


def _look_at(task: _Task, settings: Config) -> _Looked:
    one = _Looked(task)
    path, row = task.file.path, task.row
    try:
        one.kind = kind_of(path, settings)
        if one.kind is None:
            one.left = no_kind(path)
            return one
        # (a new video, where none are taken in, is most likely to stay as it is: it is not read whole)
        glance = one.kind.media == "video" and row is None and not settings.videos
        one.sha256 = "" if glance else hash_of(path)
        stat = path.stat()
        if (stat.st_size, rows.modified_at(stat)) != (task.file.size, task.file.modified):
            one.problem = "it was changing while it was read; scan again"
            return one
        if task.read or row is None or one.sha256 != row.sha256:
            one.reading = Reading()  # to be read, with others
            one.sidecars = [(beside.stored, hash_of(beside.path)) for beside in task.sidecars]
    except OSError as error:
        one.problem = error.strerror or str(error)
    return one
