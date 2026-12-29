"""Taking videos in: copied or moved into the vault, safely (Rules, sections 3 and 9).

First every file is looked into and gets its place, and nothing is written. Then workers bring each file into
`.qvideo/incoming/` and check it; one thread gives it its name, writes its rows and, in a move, removes the original.
Stopped at any moment, a file is at its source, in the vault, or both; the same import again goes on from there, and
ends as if it had not been stopped.
"""

from __future__ import annotations

import errno
import filecmp
import hashlib
import os
import shutil
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from qvideo import (
    answers,
    arrivals,
    config,
    describe,
    follow,
    index,
    naming,
    playlists,
    purposes,
    reading,
    rows,
    scan,
)
from qvideo import film as films
from qvideo import source as sources
from qvideo.database import now
from qvideo.errors import QvideoError
from qvideo.everyone import Everyone
from qvideo.files import size_in_words
from qvideo.filing import Filing, Item
from qvideo.known import NAME
from qvideo.log import Log
from qvideo.metadata import key
from qvideo.parallel import AHEAD, Workers
from qvideo.reading import Cancelled, How, Progress, never
from qvideo.rows import File, Rows
from qvideo.vault import FOLDER, Vault

INCOMING = "incoming"
FULL = {errno.ENOSPC, errno.EDQUOT, errno.EROFS}
THERE = "there already"
SAME = "the same as"
KINDS = (THERE, SAME, reading.CLIP)  # reasons that name a file


@dataclass
class Outcome:
    """How one file ended."""

    source: Path
    outcome: str  # transferred, skipped or failed
    action: str = ""  # copy or move
    destination: str = ""  # from the vault
    renamed: bool = False  # it has a number behind its name
    reason: str = ""
    sha256: str = ""
    plays: str = ""  # in every browser: yes; in some; in none: no
    tags: list[str] = field(
        default_factory=list
    )  # in the name of one that was there already, and not in that of the other
    # What a dry run saw of a file that would come: the first artist, the year, and the tags of a home video.
    by: str = ""
    year: str = ""
    tagged: list[str] = field(default_factory=list)


@dataclass
class Result:
    """How an import ended."""

    source: Path
    outcomes: list[Outcome] = field(default_factory=list)
    others: int = 0  # files that are no video
    log: Path | None = None
    import_id: int | None = None
    move: bool = False
    dry_run: bool = False
    stopped: bool = False
    videos: int = 0  # that are to come in
    bytes: int = 0  # of those, with what lies beside them
    needed: int = 0  # bytes of room that this takes
    free: int = 0
    playlists: playlists.Report = field(default_factory=playlists.Report)
    texts: describe.Report = field(default_factory=describe.Report)

    def of(self, outcome: str) -> list[Outcome]:
        return [one for one in self.outcomes if one.outcome == outcome]

    @property
    def reasons(self) -> dict[str, list[Outcome]]:
        """The files that were left, by the reason."""
        found: dict[str, list[Outcome]] = defaultdict(list)
        for one in self.of("skipped"):
            found[
                next((one_of for one_of in KINDS if one.reason.startswith(one_of)), one.reason)
            ].append(one)
        return dict(found)


Before = Callable[[Result], object]  # told what is about to come, and how much room it takes


def take_in(
    vault: Vault,
    source: Path | str,
    *,
    move: bool | None = None,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
    before: Before | None = None,
    only: Iterable[Path | str] | None = None,
) -> Result:
    """Take in the videos of a folder, or `only` these files of it. `move` is the vault's own setting unless said."""
    if vault.config.in_place:
        raise QvideoError(
            f"{vault.root} is used where it lies: qvideo puts nothing there. Add the files yourself, then: qvideo scan"
        )
    scan.heed(vault, workers=workers)  # (names.yaml may have been changed since the last time)
    taking = _Import(vault.root, vault.config, vault.purpose, vault.database, move, only=only)
    with index.keeping(vault) as changes:
        result = taking.run(
            Path(source), workers, progress, cancelled, changes.videos, changes.whole, before
        )
        result.playlists = playlists.keep(vault)  # (what one lacked may be there now)
        with Workers(workers) as pool:
            result.texts = describe.follow(vault, pool)
        return result


def dry_run(
    root: Path | str,
    source: Path | str,
    *,
    purpose: str = "home",
    move: bool | None = None,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
    only: Iterable[Path | str] | None = None,
    **settings: Any,
) -> Result:
    """What `take_in` would do. Writes nothing; the vault need not exist yet."""
    root = Path(root)
    if not Vault.exists(root):
        settled = config.new(**settings)
        said = purposes.known(purpose)
        Vault.check_free(root)
        return _Import(root.resolve(), settled, said, None, move, pretend=True, only=only).run(
            Path(source), workers, progress, cancelled
        )
    with Vault.open(root, read_only=True) as vault:
        return _Import(
            vault.root, vault.config, vault.purpose, vault.database, move, pretend=True, only=only
        ).run(Path(source), workers, progress, cancelled)


@dataclass(frozen=True)
class _Task:
    """What a worker is told of a file: where it is, where to, and what it was when it was looked at."""

    source: Path
    target: Path
    size: int
    modified: int
    parts: tuple[tuple[int, int], ...]
    link: bool  # it is moved, and is on the same disk
    beside: tuple[tuple[Path, Path], ...]  # what comes along, and where to


@dataclass(frozen=True)
class _Brought:
    """A file in `incoming/`, checked."""

    file: Path
    size: int
    sha256: str
    film_sha256: str
    beside: tuple[tuple[Path, Path], ...] = ()  # each with its original


@dataclass
class _Twin:
    """A video that is there already, or that another in this import is the same as."""

    outcome: Outcome
    film: str
    item: Item | None = None  # None: it is the one that is there, seen again
    other: Item | None = None


class _Import:
    def __init__(
        self,
        root: Path,
        settings: config.Config,
        purpose: purposes.Purpose,
        database: sqlite3.Connection | None,
        move: bool | None,
        pretend: bool = False,
        only: Iterable[Path | str] | None = None,
    ) -> None:
        self.root, self.config, self.purpose, self.database = root, settings, purpose, database
        self.move = settings.handling == "move" if move is None else move
        self.pretend, self.only = pretend, only
        self.incoming = root / FOLDER / INCOMING
        self.numbers = count(1)
        self.answers = answers.read(root / FOLDER / answers.FILE)
        self.everyone = Everyone(database, self.answers)
        # The videos there are, and those that are missing, by their film: number and path.
        self.here: dict[str, tuple[int, str]] = {}
        self.gone: dict[str, tuple[int, str]] = {}
        self.lengths: set[int] = set()  # how long the film of each is
        self.came: dict[tuple[str, int, str], str] = (
            {}
        )  # the film of each, by the file it came from
        self.paths: set[str] = set()  # every path in the database, without regard to case
        self.strangers: dict[Path, list[Path]] = {}  # files the database does not know, by folder
        self.twins: list[_Twin] = []
        if database is not None:
            for number, path, film, length, came_as, size, modified, missing in database.execute(
                "SELECT video_id, file_path, film_sha256, film_bytes, came_as, file_size_bytes, file_modified_at,"
                " missing_since IS NOT NULL FROM cx_video ORDER BY video_id DESC"
            ):
                self.paths.add(path.casefold())
                (self.gone if missing else self.here)[film] = (number, path)
                self.lengths.add(length)
                if not missing:
                    self.came[came_as, size, modified] = film
            self.rows = Rows(database, self.everyone, root)
        self.filing = Filing(purpose, self.everyone, root)

    def run(
        self,
        source: Path,
        workers: int | None,
        progress: Progress | None,
        cancelled: Cancelled,
        changed: set[int] | None = None,
        settle: bool = False,
        before: Before | None = None,
    ) -> Result:
        asked = source.expanduser().resolve()
        if asked == self.root or self.root in asked.parents:
            raise QvideoError(
                f"{asked} is in the vault itself. What was put there by hand is found with: qvideo scan"
            )
        reading.check(self.purpose.centre)
        found = (
            sources.look(asked, but=self.root)
            if self.only is None
            else sources.named(asked, self.only)
        )
        self.result = Result(
            found.folder, others=found.others, move=self.move, dry_run=self.pretend
        )
        self.log = Log(self.root / FOLDER / "logs", "import")
        self.changed = changed if changed is not None else set()
        self._tell([Outcome(path, "failed", reason=why) for path, why in found.failed])
        if not self.pretend:  # (what an import had begun to copy that was stopped)
            shutil.rmtree(self.incoming, ignore_errors=True)
        try:
            with Workers(workers) as self.workers:
                files = self._not_yet(found)
                self.workers.expect(len(files))
                how = How(
                    self.purpose.centre, self.config.time_zone, found.folder.parent, self.answers
                )
                items = self._look(files, how, progress, cancelled)
                if not self.result.stopped:
                    items = self._without_twins(items, progress, cancelled)
                if not self.result.stopped:
                    for item in items:
                        self.everyone.count(one.name for one in item.known.credits)
                    for item in items:
                        item.place = self.filing.place(item)
                    self._measure(items)
                    if self.pretend:
                        self._foretell(items)
                    elif items:
                        if before is not None:
                            before(self.result)
                        self._check_room()
                        self._bring_all(items, progress, cancelled)
        finally:
            if not self.pretend:
                self._end(settle)
        return self.result

    # --- before anything is written ---

    def _not_yet(self, found: sources.Found) -> list[sources.Candidate]:
        """When copying: those that did not come in before from this very place. The others are not even opened."""
        if self.move:
            return found.files
        above, files = found.folder.parent, []
        for one in found.files:
            film = None
            if self.came:
                try:
                    stat = one.path.stat()
                    came_as = one.path.relative_to(above).as_posix()
                    film = self.came.get(
                        (came_as, stat.st_size, rows.modified_at(stat.st_mtime_ns))
                    )
                except OSError:
                    pass  # (a worker will say what is wrong with it)
            if film is None:
                files.append(one)
            else:
                self.twins.append(_Twin(Outcome(one.path, "skipped"), film))
        return files

    def _look(
        self,
        files: Sequence[sources.Candidate],
        how: How,
        progress: Progress | None,
        cancelled: Cancelled,
    ) -> list[Item]:
        """Look into every file; those that are to come in."""
        items: list[Item] = []
        seen = 0
        for one in reading.read(self.workers, files, how, progress, cancelled):
            seen += 1
            if one.why:
                self._tell([Outcome(one.path, "failed", reason=one.why)])
            elif one.left:
                self._tell([Outcome(one.path, "skipped", reason=one.left)])
            elif one.item is None:
                self.result.others += 1
            else:
                items.append(one.item)
        self.result.stopped = seen < len(files) or cancelled()
        return items

    def _without_twins(
        self, items: list[Item], progress: Progress | None, cancelled: Cancelled
    ) -> list[Item]:
        """The same film once. Only files whose film is as long as another's need to be read whole."""
        gone: set[int] = set()  # the items that do not come in
        lengths = Counter(item.film_bytes for item in items)
        alike = [
            item
            for item in items
            if lengths[item.film_bytes] > 1 or item.film_bytes in self.lengths
        ]
        same: dict[str, list[Item]] = defaultdict(list)
        seen = 0
        for item, said in reading.fingerprints(self.workers, alike, progress, cancelled):
            seen += 1
            if isinstance(said, str):
                gone.add(id(item))
                self._tell([Outcome(item.path, "failed", reason=said)])
            elif said[1] in self.here:
                gone.add(id(item))
                self.twins.append(_Twin(Outcome(item.path, "skipped", sha256=said[0]), said[1], item))  # fmt: skip
            else:
                item.prints = said
                same[said[1]].append(item)
        self.result.stopped = seen < len(alike) or cancelled()
        for film, copies in same.items():
            best = min(copies, key=lambda one: (-_says(one), str(one.path)))
            for item in copies:
                if item is not best:
                    assert item.prints is not None
                    gone.add(id(item))
                    self.twins.append(_Twin(Outcome(item.path, "skipped", sha256=item.prints[0]), film, item, best))  # fmt: skip
        return [item for item in items if id(item) not in gone]

    def _foretell(self, items: list[Item]) -> None:
        """What would come of each file, for a dry run."""
        for item in items:
            if item.prints is not None:
                self._free(item.prints[1])
            folder, name = os.path.split(item.place)
            place = next(
                folder + "/" * bool(folder) + one
                for one in naming.choices(name)
                if not self._is_taken(self.root / folder / one)
            )
            self.paths.add(place.casefold())
            item.place = place
            action = "move" if self.move else "copy"
            known = item.known
            self._tell([Outcome(
                item.path, "transferred", action, place, os.path.basename(place) != name, plays=item.film.plays,
                by=self.everyone.of(artists[0]).shown if (artists := known.of("artist")) else "",
                year=str(known.values.get("cx_date") or "")[:4], tagged=[tag.name for tag in known.tags],
            )])  # fmt: skip
        for twin in self.twins:
            self._say_twin(twin)
        self._tell([twin.outcome for twin in self.twins])

    def _measure(self, items: Sequence[Item]) -> None:
        """How much comes in, how much room that takes, and how much there is."""
        above = self.root
        while not above.exists():
            above = above.parent
        result, disk = self.result, above.stat().st_dev
        sizes = {id(item): item.size + sum(map(_size, item.beside)) for item in items}
        result.videos, result.bytes = len(items), sum(sizes.values())
        result.free = shutil.disk_usage(above).free
        self.links = self.move and (self.pretend or _links(self.root / FOLDER))
        stays = sorted((sizes[id(item)] for item in items if self.move and _disk(item.path) == disk), reverse=True)  # fmt: skip
        # (what is moved on the same disk takes none; on one without links, only while it is on its way)
        on_the_way = 0 if self.links else sum(stays[: AHEAD * self.workers.count])
        result.needed = result.bytes - sum(stays) + on_the_way

    def _check_room(self) -> None:
        needed, free = self.result.needed, self.result.free
        if needed > free:
            raise QvideoError(
                f"There is not enough room for this: it needs {size_in_words(needed)}, and the disk of {self.root} has"
                f" {size_in_words(free)} free."
            )

    # --- bringing them ---

    def _bring_all(
        self, items: list[Item], progress: Progress | None, cancelled: Cancelled
    ) -> None:
        done, came = 0, 0
        for batch, brought in self.workers.in_order(
            self._bring, reading.by_size(items, lambda one: one.size), cancelled
        ):
            self._finish(batch, brought)
            done += len(batch)
            came += sum(item.size for item in batch)
            if progress is not None:
                total = sum(item.size for item in items)
                progress("moving" if self.move else "copying", total, came, str(batch[-1].path))
        self.result.stopped = done < len(items)

    def _bring(self, batch: Sequence[Item]) -> tuple[Sequence[Item], list[_Brought | Exception]]:
        """On a worker's thread: have a few files brought and checked in its process."""
        tasks = []
        for one in batch:
            # (a worker may outlive a qvideo that was killed: its files are never the next one's)
            target = self.incoming / f"{os.getpid()}-{next(self.numbers)}{one.path.suffix}"
            beside = tuple(
                (path, target.with_name(f"{target.name}-{n}")) for n, path in enumerate(one.beside)
            )
            tasks.append(_Task(one.path, target, one.size, one.modified, tuple(one.film.parts), self.links, beside))  # fmt: skip
        return batch, reading.one_by_one(
            self.workers, _bring, tasks, lambda one: QvideoError(reading.TOO_MUCH)
        )

    def _finish(self, batch: Sequence[Item], brought: list[_Brought | Exception]) -> None:
        """On one thread: give each file its place and its rows; then, in a move, remove the originals."""
        assert self.database is not None
        outcomes: list[Outcome] = []
        self.database.execute("BEGIN")
        try:
            for item, one in zip(batch, brought):
                outcomes.append(
                    self._failed(item, one)
                    if isinstance(one, Exception)
                    else self._settle(item, one)
                )
        finally:
            self.database.commit()
        if self.move:
            for item, one, outcome in zip(batch, brought, outcomes):
                if outcome.outcome == "transferred" and isinstance(one, _Brought):
                    self._remove_original(item, one, outcome)
        self._tell(outcomes)

    def _failed(self, item: Item, error: Exception) -> Outcome:
        if isinstance(error, OSError) and error.errno in FULL:
            raise QvideoError(
                f"{self.root} cannot take any more: {error.strerror}. Everything taken in so far is safe; make room, then run"
                " the same import again."
            ) from error
        why = (error.strerror if isinstance(error, OSError) else None) or str(error)
        return Outcome(item.path, "failed", reason=why)

    def _settle(self, item: Item, one: _Brought) -> Outcome:
        assert self.database is not None
        film = one.film_sha256
        if film in self.here:  # (its copy goes with the folder)
            there = self.here[film][1]
            return Outcome(item.path, "skipped", reason=f"{THERE}: {there}", sha256=one.sha256)
        folder, name = os.path.split(item.place)
        outcome = Outcome(item.path, "transferred", "move" if self.move else "copy", sha256=one.sha256, plays=item.film.plays)  # fmt: skip
        made: list[Path] = []
        batch = self.result.import_id
        self.database.execute("SAVEPOINT video")
        self.rows.begin()
        before = self._free(film)
        try:
            place = self._already_there(self.root / folder, one.file)
            if place is not None:
                outcome.reason = "it was there already, and is now in the vault"
            else:
                behind = [naming.behind(item.path, path) for _ours, path in one.beside]
                place = naming.place(
                    one.file, self.root / folder, name,
                    taken=lambda at: self._in_database(at) or any(os.path.lexists(naming.beside(at, end)) for end in behind),
                )  # fmt: skip
                made.append(place)
            beside = self._put_beside(item, one, place, made)
            path = naming.as_stored(place, self.root)
            file = File(path, one.size, item.modified, one.sha256, film, beside)
            number = self._write(item, file)
        except BaseException as error:
            self.database.execute("ROLLBACK TO video")
            self.database.execute("RELEASE video")
            self.rows.undo()
            self.paths |= before
            self.result.import_id = batch  # (its row, if this was the first, is gone too)
            for path_made in made:
                path_made.unlink(missing_ok=True)
            if isinstance(error, (OSError, QvideoError, sqlite3.Error)):
                return self._failed(item, error)
            raise
        self.database.execute("RELEASE video")
        self.paths.add(path.casefold())
        self.here[film] = (number, path)
        self.changed.add(number)
        outcome.destination = path
        outcome.renamed = bool(made) and place.name != name
        return outcome

    def _put_beside(self, item: Item, one: _Brought, place: Path, made: list[Path]) -> list[str]:
        """Put what comes along beside its video, under its name. What is there already with other bytes stays."""
        found = []
        for ours, original in one.beside:
            target = naming.beside(place, naming.behind(item.path, original))
            if not os.path.lexists(target):
                naming.put(ours, target)
                made.append(target)
            elif not filecmp.cmp(ours, target, shallow=False):
                self.log.add(source=str(original), outcome="skipped", reason=f"{target.name} is there, and is another")  # fmt: skip
                continue
            found.append(naming.as_stored(target, self.root))
        return found

    def _write(self, item: Item, file: File) -> int:
        assert self.database is not None
        moment = now()
        if file.film_sha256 in self.gone:  # it was missing, and here it is again
            number, _path = self.gone[file.film_sha256]
            self.rows.replace(number, item, file, moment)
            del self.gone[file.film_sha256]
            return number
        if self.result.import_id is None:
            self.result.import_id = rows.new_import(
                self.database, "move" if self.move else "copy", str(self.result.source), moment
            )
        self.database.execute(
            "UPDATE cx_import SET videos_added = videos_added + 1 WHERE import_id = ?",
            (self.result.import_id,),
        )
        return self.rows.add(item, file, self.result.import_id, moment)

    def _free(self, film: str) -> set[str]:
        """A video that was missing may have the path it had; that path."""
        its = {self.gone[film][1].casefold()} if film in self.gone else set()
        self.paths -= its
        return its

    def _in_database(self, path: Path) -> bool:
        return naming.as_stored(path, self.root).casefold() in self.paths

    def _is_taken(self, path: Path) -> bool:
        return self._in_database(path) or os.path.lexists(path)

    def _already_there(self, folder: Path, ours: Path) -> Path | None:
        """A file with these very bytes, where this one would go, that the database does not know: an import
        was stopped after placing it, or a person put it there."""
        if folder not in self.strangers:
            files = (
                [folder / one for one in os.listdir(folder) if not one.startswith(".")]
                if folder.is_dir()
                else []
            )
            self.strangers[folder] = [one for one in files if not self._in_database(one)]
        size = ours.stat().st_size
        for one in self.strangers[folder]:
            if (
                one.suffix.lower() == ours.suffix.lower()
                and one.is_file()
                and one.stat().st_size == size
                and (os.path.samefile(one, ours) or filecmp.cmp(one, ours, shallow=False))
            ):
                self.strangers[folder].remove(one)
                return one
        return None

    # --- in a move ---

    def _remove_original(self, item: Item, one: _Brought, outcome: Outcome) -> None:
        """The copy is checked and recorded: the original may go, unless it has changed since."""
        try:
            stat = item.path.stat()
            if (stat.st_size, stat.st_mtime_ns) != (item.size, item.modified):
                outcome.reason = "the original changed after it was copied, so it was left"
                return
            item.path.unlink()
            for _ours, original in one.beside:
                if self._is_beside(outcome.destination, item.path, original):
                    original.unlink()
        except OSError as error:
            outcome.reason = f"the original could not be removed: {error.strerror}"

    def _is_beside(self, path: str, video: Path, original: Path) -> bool:
        """Whether what lies beside a video is there, just the same, beside the one of the vault."""
        there = naming.beside(self.root / path, naming.behind(video, original))
        return there.is_file() and filecmp.cmp(there, original, shallow=False)

    def _say_twin(self, twin: _Twin) -> str | None:
        """Say of what it is a second one, and which tags its name has that the other's lacks; the other's path."""
        outcome, there = twin.outcome, None
        if twin.film in self.here:
            assert self.database is not None
            number, there = self.here[twin.film]
            other = {spelling for (spelling,) in self.database.execute("SELECT spelling FROM cx_video_tag WHERE video_id = ?", (number,))}  # fmt: skip
        else:  # (which would come in, or has not)
            assert twin.other is not None
            other = {tag.name for tag in twin.other.known.tags}
        outcome.reason = f"{THERE}: {there}" if there else f"{SAME} {twin.other.path if twin.other else ''}"  # fmt: skip
        outcome.destination = there or (twin.other.place if twin.other else "")
        keys, tags = set(map(key, other)), twin.item.known.tags if twin.item else ()
        outcome.tags = [tag.name for tag in tags if key(tag.name) not in keys]
        return there

    def _twins_gone(self) -> None:
        """Say of what each is a second one. In a move it goes too, when the vault has its very bytes, and those of what lies
        beside it."""
        for twin in self.twins:
            there, outcome = self._say_twin(twin), twin.outcome
            if there is None or not self.move or self.result.stopped:
                continue
            try:
                same = _size(self.root / there) == _size(outcome.source) and filecmp.cmp(
                    outcome.source, self.root / there, shallow=False
                )
                beside = twin.item.beside if twin.item else ()
                if not same:
                    outcome.reason += "; it is not the very same file, so it was left"
                elif outcome.tags:
                    outcome.reason += "; its name says more, so it was left"
                elif not all(self._is_beside(there, outcome.source, one) for one in beside):
                    outcome.reason += "; what lies beside it is not there, so it was left"
                else:
                    outcome.source.unlink()
                    for one in beside:
                        one.unlink()
                    outcome.reason += "; the original was removed"
            except OSError as error:
                outcome.reason += f"; it was left: {error.strerror}"
        self._tell([twin.outcome for twin in self.twins])

    # --- the end ---

    def _end(self, settle: bool) -> None:
        assert self.database is not None
        self._twins_gone()
        with self.database:
            if self.changed or settle:
                self.changed |= self.rows.settle()
            if self.result.import_id is not None:
                self.database.execute(
                    "UPDATE cx_import SET finished_at = ? WHERE import_id = ?",
                    (now(), self.result.import_id),
                )
        if self.result.others:
            what = f"{self.result.others:,} files there are no video" if self.result.others > 1 else "1 file there is no video"  # fmt: skip
            self.log.add(source=str(self.result.source), outcome="passed by", reason=what)
        arrivals.keep(self.database, self.root / FOLDER)
        shutil.rmtree(self.incoming, ignore_errors=True)
        self.log.close()
        self.result.log = self.log.path

    def _tell(self, outcomes: Sequence[Outcome]) -> None:
        self.result.outcomes += outcomes
        if self.pretend:
            return
        for one in outcomes:
            self.log.add(
                source=str(one.source), action=one.action, destination=one.destination if one.outcome == "transferred" else "",
                renamed="yes" if one.renamed else "", outcome=one.outcome, reason=one.reason, sha256=one.sha256,
            )  # fmt: skip
        self.log.flush()


def _says(item: Item) -> int:
    """How much the name of a file says."""
    known = item.known
    return sum(source == NAME for source in known.sources.values()) + len(known.tags)


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _disk(path: Path) -> int:
    try:
        return path.stat().st_dev
    except OSError:
        return -1


def _links(folder: Path) -> bool:
    """Whether a file can have a second name on this disk."""
    one, two = folder / "one name", folder / "another"
    try:
        one.write_bytes(b"")
        two.unlink(missing_ok=True)
        os.link(one, two)
    except OSError:
        return False
    finally:
        for path in (one, two):
            path.unlink(missing_ok=True)
    return True


# --- in the workers' processes ---


def _bring(tasks: Sequence[_Task]) -> list[_Brought | Exception]:
    done: list[_Brought | Exception] = []
    for task in tasks:
        try:
            done.append(_one(task))
        except (OSError, QvideoError) as error:
            for path in (task.target, *(target for _source, target in task.beside)):
                path.unlink(missing_ok=True)
            done.append(error)
    return done


def _one(task: _Task) -> _Brought:
    """Bring a file, and what lies beside it. A copy is read back, and compared."""
    task.target.parent.mkdir(parents=True, exist_ok=True)
    linked = task.link and _link(task.source, task.target)
    digest = None if linked else _copy(task.source, task.target)
    stat = task.source.stat()
    if (stat.st_size, stat.st_mtime_ns) != (task.size, task.modified):
        raise QvideoError("it changed while it was being copied")
    whole, film = films.prints(task.target, task.parts)
    if digest is not None and digest != whole:
        raise QvideoError("its copy is not the same as the file: the disk may be failing")
    beside = []
    for source, target in task.beside:
        try:
            if not (task.link and _link(source, target)):
                _copy(source, target)
            beside.append((target, source))
        except FileNotFoundError:  # (it was there when the folder was read)
            continue
    return _Brought(task.target, task.size, whole, film, tuple(beside))


def _link(source: Path, target: Path) -> bool:
    """Give the file a second name, which takes no room and no time: in a move on the same disk."""
    if source.is_symlink():
        return False
    try:
        os.link(source, target)
    except FileNotFoundError:
        raise
    except OSError:
        return False
    return True


def _copy(source: Path, target: Path) -> str:
    """Copy a file, with its time; the fingerprint of what was read."""
    digest = hashlib.sha256()
    with open(source, "rb") as original, open(target, "wb") as copy:
        while data := original.read(films.CHUNK):
            digest.update(data)
            copy.write(data)
        copy.flush()
        os.fsync(copy.fileno())
    stat = source.stat()
    os.utime(target, ns=(stat.st_mtime_ns, stat.st_mtime_ns))
    return digest.hexdigest()
