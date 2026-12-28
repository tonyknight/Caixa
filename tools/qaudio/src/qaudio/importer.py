"""Taking audio in: copied or moved into the vault, safely (Rules, sections 4 and 8).

First every file is looked into and gets its place: each album is judged as a whole, and nothing is
written. Then workers copy each file into `.qaudio/incoming/` and check the copy; one thread gives it its
name, writes its rows and, in a move, removes the original. Stopped at any moment, a file is at its source,
in the vault, or both; the same import again goes on from there, and ends as if it had not been stopped.
"""

from __future__ import annotations

import errno
import filecmp
import hashlib
import json
import os
import shutil
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from typing import Any, Sequence

from qaudio import (
    answers,
    arrivals,
    bring,
    scan,
    config,
    convert,
    covers,
    describe,
    ffmpeg,
    index,
    m3u,
    names,
    naming,
    playlists,
    purposes,
    raw,
    reading,
    rows,
    sound,
    source as sources,
    tags,
)
from qaudio.database import now
from qaudio.errors import QaudioError
from qaudio.everyone import Everyone
from qaudio.files import write_bytes, write_text
from qaudio.filing import Album, Albums, Filing, Item, Judged, meet, plan, together
from qaudio.log import Log
from qaudio.parallel import Workers
from qaudio.reading import Cancelled, Progress, never
from qaudio.rows import File, Rows
from qaudio.sound import CHUNK, Sound
from qaudio.tags import Tags
from qaudio.vault import FOLDER, Vault

INCOMING = "incoming"
JUDGED = "albums.json"  # there: whose the albums are of an import that was stopped
BATCH = 8  # files a worker takes at a time, and one transaction in the database
FULL = {errno.ENOSPC, errno.EDQUOT, errno.EROFS}

PROTECTED = "copy-protected"
NOT_PLAYED = "browsers cannot play it, and converting it needs FFmpeg"
CONVERTED = "converted; the original stays"


@dataclass
class Outcome:
    """How one file ended."""

    source: Path
    outcome: str  # transferred, skipped or failed
    action: str = ""  # copy, move or convert
    destination: str = ""  # from the vault
    renamed: bool = False
    reason: str = ""
    sha256: str = ""
    # What a dry run saw of a file that would come: whose it is (the artist, or the show), its album, and its year.
    by: str = ""
    album: str = ""
    year: str = ""


@dataclass
class Result:
    """How an import ended."""

    source: Path
    outcomes: list[Outcome] = field(default_factory=list)
    others: int = 0  # files that are no audio
    log: Path | None = None
    import_id: int | None = None
    move: bool = False
    dry_run: bool = False
    stopped: bool = False
    playlists: playlists.Report = field(default_factory=playlists.Report)

    def of(self, outcome: str) -> list[Outcome]:
        return [one for one in self.outcomes if one.outcome == outcome]

    @property
    def reasons(self) -> dict[str, list[Outcome]]:
        """The files that were left, by the reason."""
        found: dict[str, list[Outcome]] = defaultdict(list)
        for one in self.of("skipped"):
            found[one.reason.split(" of ")[0]].append(one)
        return dict(found)


def take_in(
    vault: Vault,
    source: Path | str,
    *,
    move: bool | None = None,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Result:
    """Take in the audio of a folder. `move` is the vault's own setting unless said."""
    if vault.config.in_place:
        raise QaudioError(
            f"{vault.root} is used where it lies: qaudio puts nothing there. Add the files yourself, then: qaudio scan"
        )
    if bring.follow(vault) or bring.marked(vault.database):
        scan.again(vault, workers=workers)
    taking = _Import(vault.root, vault.config, vault.purpose, vault.database, move)
    with index.keeping(vault) as changes:
        result = taking.run(
            Path(source), workers, progress, cancelled, changes.recordings, settle=changes.whole
        )
        if not result.stopped:
            with Workers(workers) as pool:
                result.stopped = not covers.keep(
                    vault, pool, changes.recordings, None, changes.whole, progress, cancelled
                )
                if not result.stopped:
                    describe.follow(vault, pool, changes.recordings)
        result.playlists = playlists.keep(vault)  # (what one lacked may be there now)
        if not result.stopped and m3u.take(vault, taking.lists, taking.came_as()):
            result.playlists += playlists.keep(vault)
    if bring.marked(vault.database):  # two names there turned out to be one
        scan.again(vault, workers=workers)
    return result


def dry_run(
    root: Path | str,
    source: Path | str,
    *,
    purpose: str = "music",
    move: bool | None = None,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled = never,
    **settings: Any,
) -> Result:
    """What `take_in` would do. Writes nothing; the vault need not exist yet."""
    root = Path(root)
    if not Vault.exists(root):
        settled = config.new(**settings)
        said = purposes.known(purpose)
        Vault.check_free(root)
        return _Import(root.resolve(), settled, said, None, move, pretend=True).run(
            Path(source), workers, progress, cancelled
        )
    with Vault.open(root, read_only=True) as vault:
        return _Import(
            vault.root, vault.config, vault.purpose, vault.database, move, pretend=True
        ).run(Path(source), workers, progress, cancelled)


@dataclass(frozen=True)
class _Task:
    """What a worker is told of a file: where it is, where to, and what it was when it was looked at."""

    source: Path
    target: Path
    size: int
    modified: int
    sound: Sound
    above: Path | None  # as `reading.look` takes it


@dataclass(frozen=True)
class _Brought:
    """A copy, checked."""

    file: Path
    size: int
    sha256: str
    sound_sha256: str
    source_sound_sha256: str | None = None  # of the file it was converted from
    sound: Sound | None = None  # what a converted file is like, and what its tags say
    tags: Tags | None = None


class _Import:
    def __init__(
        self,
        root: Path,
        settings: config.Config,
        purpose: purposes.Purpose,
        database: sqlite3.Connection | None,
        move: bool | None,
        pretend: bool = False,
    ) -> None:
        self.root, self.config, self.purpose, self.database = root, settings, purpose, database
        self.above: Path | None = None  # for spoken word: where the folders begin that may be called after a show
        self.move = settings.handling == "move" if move is None else move
        self.pretend = pretend
        self.incoming = root / FOLDER / INCOMING
        self.numbers = count(1)
        self.everyone = Everyone(database, answers.read(root / FOLDER / answers.FILE))
        self.here: dict[str, tuple[int, str]] = (
            {}
        )  # the recordings there are, by their sound: number and path
        self.gone: dict[str, tuple[int, str]] = {}  # those that are missing
        self.sizes: set[int] = set()  # how many bytes the sound of each is
        self.paths: set[str] = set()  # every path in the database, without regard to case
        self.converted = False  # the vault has recordings that were converted
        self.strangers: dict[Path, list[Path]] = {}  # files the database does not know, by folder
        folders: list[tuple[str, str]] = []
        if database is not None:
            for number, path, heard, origin, size, missing in database.execute(
                "SELECT recording_id, file_path, sound_sha256, source_sound_sha256, sound_bytes, missing_since IS NOT NULL FROM"
                " cx_recording ORDER BY recording_id DESC"
            ):
                self.paths.add(path.casefold())
                for one in filter(None, (heard, origin)):
                    (self.gone if missing else self.here)[one] = (number, path)
                self.sizes.add(size)
                self.converted = self.converted or origin is not None
            folders = [
                (folder.casefold(), key)
                for folder, key in database.execute(
                    "SELECT folder, release_key FROM cx_release WHERE folder IS NOT NULL"
                )
            ]
        self.filing = Filing(purpose, self.everyone, root, folders)
        self.beside: dict[Album | None, Path] = {}  # the pictures that come with an album
        self.duplicates: list[tuple[Outcome, str]] = []  # and the fingerprint of the sound
        if database is not None:
            self.rows = Rows(database, self.everyone, purpose.centre)

    def run(
        self,
        source: Path,
        workers: int | None,
        progress: Progress | None,
        cancelled: Cancelled,
        changed: set[int] | None = None,
        settle: bool = False,
    ) -> Result:
        asked = source.expanduser().resolve()
        if asked == self.root or self.root in asked.parents:
            raise QaudioError(
                f"{asked} is in the vault itself. What was put there by hand is found with: qaudio scan"
            )
        found = sources.look(asked, but=self.root)
        if self.purpose.centre == "show":  # (the folder that is brought may be called after its show itself)
            self.above = (asked if asked.is_dir() else asked.parent).parent
        self.lists = found.lists
        self.result = Result(
            found.folder, others=found.others, move=self.move, dry_run=self.pretend
        )
        self.log = Log(self.root / FOLDER / "logs", "import")
        self.changed = changed if changed is not None else set()
        self._tell([Outcome(path, "failed", reason=why) for path, why in found.failed])
        judged = self._left_behind(asked)
        try:
            with Workers(workers) as self.workers:
                self.workers.expect(len(found.files))
                items = self._look(found.files, progress, cancelled)
                if not self.result.stopped:
                    items = self._without_duplicates(items, progress, cancelled)
                if not self.result.stopped:
                    albums = Albums(self.everyone, self.database, judged)
                    meet(items, self.everyone)
                    if self.database is not None and not self.pretend:
                        with self.database:
                            bring.join(self.database, self.everyone)
                    plan(items, albums, self.filing)
                    if self.pretend:
                        self._foretell(items)
                    elif items:
                        self._check_room(items)
                        self._note(asked, albums.decided)
                        self._note_pictures(found.pictures, items)
                        self._bring_all(items, progress, cancelled)
                        self._bring_portraits(found, items)
        finally:
            if not self.pretend:
                self._end(settle)
        return self.result

    # --- before anything is written ---

    def _look(
        self, paths: Sequence[Path], progress: Progress | None, cancelled: Cancelled
    ) -> list[Item]:
        """Look into every file; those that are to come in."""
        items: list[Item] = []
        seen = 0
        for one in reading.read(
            self.workers, paths, self.above, progress, cancelled
        ):
            seen += 1
            if one.why:
                self._tell([Outcome(one.path, "failed", reason=one.why)])
            elif one.item is None:
                self.result.others += 1
            elif one.item.sound.protected:
                self._tell([Outcome(one.path, "skipped", reason=PROTECTED)])
            elif not one.item.sound.plays_everywhere and ffmpeg.tool() is None:
                self._tell([Outcome(one.path, "skipped", reason=NOT_PLAYED)])
            else:
                one.item.ending = ending(one.item)
                items.append(one.item)
        self.result.stopped = seen < len(paths) or cancelled()
        return items

    def _without_duplicates(
        self, items: list[Item], progress: Progress | None, cancelled: Cancelled
    ) -> list[Item]:
        """The same sound once. Only files whose sound is as long as another's need to be read whole."""
        sizes = Counter(_bytes(item) for item in items)
        alike = [
            item
            for item in items
            if sizes[_bytes(item)] > 1
            or _bytes(item) in self.sizes
            or (self.converted and _converts(item))
        ]
        same: dict[str, list[Item]] = defaultdict(list)
        gone: set[int] = set()  # the items that do not come in
        seen = 0
        for item, said in reading.fingerprints(self.workers, alike, progress, cancelled):
            seen += 1
            if isinstance(said, str):
                gone.add(id(item))
                self._tell([Outcome(item.path, "failed", reason=said)])
            elif said[1] in self.here:
                gone.add(id(item))
                self.duplicates.append((Outcome(item.path, "skipped", sha256=said[0]), said[1]))
            else:
                item.known = said
                same[said[1]].append(item)
        self.result.stopped = seen < len(alike) or cancelled()
        for heard, copies in same.items():
            best = min(
                copies,
                key=lambda one: (
                    "cx_album" not in one.tags.values,
                    -rows.tags_of(one.tags),
                    str(one.path),
                ),
            )
            for item in copies:
                if item is not best:
                    assert item.known is not None
                    gone.add(id(item))
                    self.duplicates.append(
                        (
                            Outcome(
                                item.path, "skipped", reason=str(best.path), sha256=item.known[0]
                            ),
                            heard,
                        )
                    )
        return [item for item in items if id(item) not in gone]

    def _foretell(self, items: list[Item]) -> None:
        """What would come of each file, for a dry run."""
        action = "move" if self.move else "copy"
        for item in items:
            if item.known is not None:
                self._free(item.known[1])
            folder, name = os.path.split(item.place)
            place = next(
                folder + "/" * bool(folder) + one
                for one in naming.choices(name)
                if not self._is_taken(self.root / folder / one)
            )
            self.paths.add(place.casefold())
            how = "convert" if _converts(item) else action
            outcome = Outcome(item.path, "transferred", how, place, place != item.place)
            if whose := item.tags.of(self.purpose.centre):
                outcome.by = self.everyone.of(whose[0]).shown
            if item.album is not None:
                outcome.album = item.album.title
            outcome.year = str(item.tags.values.get("cx_date") or "")[:4]
            self._tell([outcome])
        for outcome, heard in self.duplicates:
            if heard in self.here:
                outcome.reason = self.here[heard][1]
            outcome.reason = f"duplicate of {outcome.reason}"
            self._tell([outcome])

    def _check_room(self, items: list[Item]) -> None:
        above = self.root
        while not above.exists():
            above = above.parent
        free = shutil.disk_usage(above).free
        # (what is moved on the same disk needs room for one file at a time, the converted ones for good)
        moved = [
            one.size
            for one in items
            if self.move and not _converts(one) and _disk(one.path) == above.stat().st_dev
        ]
        needed = sum(item.size for item in items) - sum(moved) + max(moved, default=0)
        if needed > free:
            raise QaudioError(
                f"There is not enough room for this: it needs {needed / 1e9:,.1f} GB, and {above} has {free / 1e9:,.1f} GB free."
            )

    def _note_pictures(self, pictures: Sequence[Path], items: Sequence[Item]) -> None:
        """The picture beside the songs of one album, and of no other, comes with them."""
        albums: dict[str, set[Album | None]] = defaultdict(set)
        for item in items:
            albums[item.folder].add(item.album)
        there = covers.best(pictures)
        for folder in sorted(
            there, key=lambda one: len(one.parts)
        ):  # (that of the album before one of a disc)
            here = albums.get(together(folder), set())
            if len(here) == 1 and (album := next(iter(here))) is not None:
                self.beside.setdefault(album, there[folder])

    def _bring_portraits(self, found: sources.Found, items: Sequence[Item]) -> None:
        """`artist.jpg` or `show.jpg` comes along when everything beneath it is theirs; so does any other picture beside
        the episodes of one show, which have no album it could belong to."""
        shows = self.purpose.centre == "show"
        pictures = covers.best(found.portraits)
        if shows:
            pictures = covers.best(found.pictures) | pictures
        homes: dict[Path, set[str]] = defaultdict(
            set
        )  # whose folder in the vault what lies here went to
        for item in items:
            home = item.place.partition("/")[0]
            who = item.tags.of("show") if shows else item.tags.of("album_artist") + item.tags.of("artist")  # fmt: skip
            theirs = names.key(home) in map(names.key, who)
            for folder in item.path.parents:
                homes[folder].add(home if theirs else "")
        for folder in sorted(pictures, key=lambda one: len(one.parts)):
            if len(homes[folder]) == 1 and (home := next(iter(homes[folder]))):
                there = self.root / home
                if there.is_dir() and not any(sources.PORTRAIT.fullmatch(one) for one in os.listdir(there)):  # fmt: skip
                    self._put_picture(pictures[folder], home, self.purpose.centre)

    def _bring_picture(self, album: Album) -> None:
        """Put it in the album's folder, if that has none."""
        picture, folder = self.beside.pop(album), album.folder
        if folder is not None and not covers.beside([self.root / folder]):
            self._put_picture(picture, folder, "cover")

    def _put_picture(self, picture: Path, folder: str, stem: str) -> None:
        name = f"{stem}{picture.suffix.lower()}"
        try:
            stat = picture.stat()
            write_bytes(self.root / folder / name, picture.read_bytes())
            os.utime(self.root / folder / name, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            self.log.add(
                source=str(picture),
                action="copy",
                destination=f"{folder}/{name}",
                outcome="transferred",
            )
        except OSError as error:
            self.log.add(source=str(picture), outcome="failed", reason=error.strerror or str(error))

    # --- the import before this one ---

    def _left_behind(self, source: Path) -> Judged:
        """Whose the albums are, as an import of this folder decided that was stopped. What it had begun to
        copy goes."""
        judged: Judged = {}
        if self.pretend and not self.incoming.is_dir():
            return judged
        try:
            said = json.loads((self.incoming / JUDGED).read_text("utf-8"))
            if said["source"] == str(source):
                judged = {(folder, album): owner for folder, album, owner in said["albums"]}
        except (OSError, ValueError, KeyError, TypeError):
            pass
        if not self.pretend:
            self._empty(keep=bool(judged))
        return judged

    def _note(self, source: Path, decided: Judged) -> None:
        albums = [[folder, album, owner] for (folder, album), owner in decided.items()]
        write_text(
            self.incoming / JUDGED,
            json.dumps({"source": str(source), "albums": albums}, ensure_ascii=False),
        )

    def _empty(self, keep: bool) -> None:
        if not keep:
            shutil.rmtree(self.incoming, ignore_errors=True)
        elif self.incoming.is_dir():
            for one in self.incoming.iterdir():
                if one.name != JUDGED:
                    one.unlink(missing_ok=True)

    # --- copying ---

    def _bring_all(
        self, items: list[Item], progress: Progress | None, cancelled: Cancelled
    ) -> None:
        done = 0
        for batch, brought in self.workers.in_order(
            self._bring, reading.pieces(items, BATCH), cancelled
        ):
            self._finish(batch, brought)
            done += len(batch)
            if progress is not None:
                progress(
                    "moving" if self.move else "copying", len(items), done, str(batch[-1].path)
                )
        self.result.stopped = done < len(items)

    def _bring(self, batch: Sequence[Item]) -> tuple[Sequence[Item], list[_Brought | Exception]]:
        """On a worker's thread: have a few files copied and checked in its process."""
        # (a worker may outlive a qaudio that was killed: its files are never the next one's)
        tasks = [
            _Task(
                one.path,
                self.incoming / f"{os.getpid()}-{next(self.numbers)}{one.ending}",
                one.size,
                one.modified,
                one.sound,
                self.above,
            )
            for one in batch
        ]
        return batch, reading.one_by_one(
            self.workers, _bring, tasks, lambda one: QaudioError(reading.TOO_MUCH)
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
        for item, outcome in zip(batch, outcomes):
            if (
                outcome.outcome == "transferred"
                and item.album in self.beside
                and item.tags.picture is None
            ):
                assert item.album is not None
                self._bring_picture(item.album)
        if self.move:
            for item, outcome in zip(batch, outcomes):
                if outcome.outcome == "transferred" and outcome.action == "move":
                    self._remove_original(item, outcome)
        self._tell(outcomes)

    def _failed(self, item: Item, error: Exception) -> Outcome:
        if isinstance(error, OSError) and error.errno in FULL:
            raise QaudioError(
                f"{self.root} cannot take any more: {error.strerror}. Everything taken in so far is safe; make room, then run"
                " the same import again."
            ) from error
        why = (error.strerror if isinstance(error, OSError) else None) or str(error)
        return Outcome(item.path, "failed", reason=why)

    def _settle(self, item: Item, one: _Brought) -> Outcome:
        assert self.database is not None
        heard = one.source_sound_sha256 or one.sound_sha256
        if heard in self.here:  # (its copy goes with the folder)
            there = self.here[heard][1]
            return Outcome(item.path, "skipped", reason=f"duplicate of {there}", sha256=one.sha256)
        folder, name = os.path.split(item.place)
        outcome = Outcome(
            item.path, "transferred", "move" if self.move else "copy", sha256=one.sha256
        )
        origin: str | None = None
        if (
            one.sound is not None and one.tags is not None
        ):  # it was converted, and is what it is now
            outcome.action, outcome.reason, origin = "convert", CONVERTED, item.sound.kind
            item.sound, item.tags = one.sound, one.tags
        made: Path | None = None
        batch = self.result.import_id
        self.database.execute("SAVEPOINT recording")
        self.rows.begin()
        before = self._free(heard)
        try:
            place = self._already_there(self.root / folder, name, one.file)
            if place is not None:
                outcome.reason = "it was there already, and is now in the vault"
            else:
                place = made = naming.place(
                    one.file, self.root / folder, name, taken=self._in_database
                )
            path = naming.as_stored(place, self.root)
            file = File(
                path,
                one.size,
                item.modified,
                one.sha256,
                one.sound_sha256,
                origin,
                one.source_sound_sha256,
            )
            number = self._write(item, file)
        except BaseException as error:
            self.database.execute("ROLLBACK TO recording")
            self.database.execute("RELEASE recording")
            self.rows.undo()
            self.paths |= before
            self.result.import_id = batch  # (its row, if this was the first, is gone too)
            if made is not None:
                made.unlink(missing_ok=True)
            if isinstance(error, (OSError, QaudioError, sqlite3.Error)):
                return self._failed(item, error)
            raise
        self.database.execute("RELEASE recording")
        self.paths.add(path.casefold())
        self.here[one.sound_sha256] = self.here[heard] = (number, path)
        self.changed.add(number)
        outcome.destination, outcome.renamed = path, made is not None and place.name != name
        return outcome

    def _write(self, item: Item, file: File) -> int:
        assert self.database is not None
        moment = now()
        if file.sound_sha256 in self.gone:  # it was missing, and here it is again
            number, _path = self.gone[file.sound_sha256]
            self.rows.replace(number, item, file, moment)
            del self.gone[file.sound_sha256]
            return number
        if self.result.import_id is None:
            self.result.import_id = rows.new_import(
                self.database, "move" if self.move else "copy", str(self.result.source), moment
            )
        self.database.execute(
            "UPDATE cx_import SET recordings_added = recordings_added + 1 WHERE import_id = ?",
            (self.result.import_id,),
        )
        return self.rows.add(item, file, self.result.import_id, moment)

    def _free(self, heard: str) -> set[str]:
        """A recording that was missing may have the path it had; that path."""
        its = {self.gone[heard][1].casefold()} if heard in self.gone else set()
        self.paths -= its
        return its

    def _in_database(self, path: Path) -> bool:
        return naming.as_stored(path, self.root).casefold() in self.paths

    def _is_taken(self, path: Path) -> bool:
        return self._in_database(path) or os.path.lexists(path)

    def _already_there(self, folder: Path, name: str, ours: Path) -> Path | None:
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
                one.suffix == ours.suffix
                and one.is_file()
                and one.stat().st_size == size
                and filecmp.cmp(one, ours, shallow=False)
            ):
                self.strangers[folder].remove(one)
                return one
        return None

    def came_as(self) -> dict[Path, int]:
        """Which recording each file of the source is now, as far as it is in the vault."""
        assert self.database is not None
        there = "SELECT file_path, recording_id FROM cx_recording"
        numbers = dict(self.database.execute(there)) if self.lists else {}
        came = {
            one.source: numbers[one.destination]
            for one in self.result.of("transferred")
            if one.destination in numbers
        }
        for outcome, heard in self.duplicates:
            if heard in self.here:
                came[outcome.source] = self.here[heard][0]
        return came

    # --- in a move ---

    def _remove_original(self, item: Item, outcome: Outcome) -> None:
        """The copy is checked and recorded: the original may go, unless it has changed since."""
        try:
            stat = item.path.stat()
            if (stat.st_size, stat.st_mtime_ns) != (item.size, item.modified):
                outcome.reason = "the original changed after it was copied, so it was left"
            else:
                item.path.unlink()
        except OSError as error:
            outcome.reason = f"the original could not be removed: {error.strerror}"

    def _duplicates_gone(self) -> None:
        """Say of what each duplicate is one. In a move it goes too, when the vault has its very bytes."""
        for outcome, heard in self.duplicates:
            if heard not in self.here:
                outcome.reason = f"duplicate of {outcome.reason}"  # which has not come in
                continue
            kept = self.root / self.here[heard][1]
            outcome.reason = f"duplicate of {self.here[heard][1]}"
            if not self.move or self.result.stopped:
                continue
            try:
                same = kept.stat().st_size == outcome.source.stat().st_size and filecmp.cmp(
                    outcome.source, kept, shallow=False
                )
                if same:
                    outcome.source.unlink()
                outcome.reason += (
                    "; the original was removed"
                    if same
                    else "; it is not the very same file, so it was left"
                )
            except OSError as error:
                outcome.reason += f"; it was left: {error.strerror}"
        self._tell([outcome for outcome, _heard in self.duplicates])

    # --- the end ---

    def _end(self, settle: bool) -> None:
        assert self.database is not None
        self._duplicates_gone()
        with self.database:
            if self.changed or settle:
                self.rows.settle()
            if self.result.import_id is not None:
                self.database.execute(
                    "UPDATE cx_import SET finished_at = ? WHERE import_id = ?",
                    (now(), self.result.import_id),
                )
        if self.result.others:
            what = (
                f"{self.result.others:,} files there are no audio"
                if self.result.others > 1
                else "1 file there is no audio"
            )
            self.log.add(source=str(self.result.source), outcome="passed by", reason=what)
        arrivals.keep(self.database, self.root / FOLDER)
        self._empty(keep=self.result.stopped)
        self.log.close()
        self.result.log = self.log.path

    def _tell(self, outcomes: Sequence[Outcome]) -> None:
        self.result.outcomes += outcomes
        if self.pretend:
            return
        for one in outcomes:
            self.log.add(
                source=str(one.source), action=one.action, destination=one.destination, renamed="yes" if one.renamed else "",
                outcome=one.outcome, reason=one.reason, sha256=one.sha256,
            )  # fmt: skip
        self.log.flush()


def _converts(item: Item) -> bool:
    return not item.sound.plays_everywhere


def ending(item: Item) -> str:
    """What the file is called at the end: what is inside says so."""
    if _converts(item):
        return convert.ending(item.sound)
    if item.sound.container == "mp4":
        own = item.path.suffix.lower()
        return own if own in (".mp4", ".m4b") else ".m4a"
    return f".{item.sound.kind}"


def _bytes(item: Item) -> int:
    return sum(size for _start, size in item.sound.parts)


def _disk(path: Path) -> int:
    return path.stat().st_dev


# --- in the workers' processes ---


def _bring(tasks: Sequence[_Task]) -> list[_Brought | Exception]:
    done: list[_Brought | Exception] = []
    for task in tasks:
        try:
            done.append(_copy(task) if task.sound.plays_everywhere else _convert(task))
        except (OSError, QaudioError) as error:
            task.target.unlink(missing_ok=True)
            done.append(error)
    return done


def _copy(task: _Task) -> _Brought:
    """Copy a file, and read the copy back."""
    task.target.parent.mkdir(parents=True, exist_ok=True)
    before, size = hashlib.sha256(), 0
    with open(task.source, "rb") as source, open(task.target, "wb") as target:
        while data := source.read(CHUNK):
            before.update(data)
            size += target.write(data)
        target.flush()
        os.fsync(target.fileno())
    _unchanged(task, size)
    whole, heard = reading.prints(task.target, task.sound.parts)
    if whole != before.hexdigest():
        raise QaudioError("its copy is not the same as the file: the disk may be failing")
    os.utime(task.target, ns=(task.modified, task.modified))
    return _Brought(task.target, size, whole, heard)


def _unchanged(task: _Task, size: int) -> None:
    stat = task.source.stat()
    if (stat.st_size, stat.st_mtime_ns, size) != (task.size, task.modified, task.size):
        raise QaudioError("it changed while it was being copied")


def _convert(task: _Task) -> _Brought:
    """Make of a file one that browsers play. What its tags say is read from what came out."""
    task.target.parent.mkdir(parents=True, exist_ok=True)
    said = sound.look(task.source)  # (with its tags, which were not kept)
    if said is None:
        raise QaudioError("it changed while it was being converted")
    made = convert.convert(task.source, said, task.target)
    _unchanged(task, task.source.stat().st_size)
    before = sound.fingerprint(task.source, said)
    found = tags.make(
        raw.read(task.target, made), task.source.stem, task.above is not None, reading.folders(task.source, task.above)
    )  # fmt: skip
    found.cover, made.tags = None, []
    whole, heard = reading.prints(task.target, made.parts)
    with open(task.target, "rb") as file:
        os.fsync(file.fileno())
    os.utime(task.target, ns=(task.modified, task.modified))
    return _Brought(task.target, task.target.stat().st_size, whole, heard, before, made, found)
