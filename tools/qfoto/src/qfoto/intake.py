"""Taking photos in: copied or moved into the dated folders, safely (Rules, sections 3 and 5).

Workers copy each photo into `.qfoto/incoming/`, check the copy and read it. One thread then gives it
its name, writes its rows and, in a move, removes the original. Stopped at any moment, a photo is at
its source, in the library, or both; run again, the import ends as if it had not been stopped.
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
from itertools import count, islice
from pathlib import Path
from typing import Any, Callable, Iterator

from qfoto import albums, config, convert, faces, index, live, metadata, naming, rows, thumbnails
from qfoto import video
from qfoto import source as sources
from qfoto.database import now
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool, find
from qfoto.library import FOLDER, Library
from qfoto.log import Log
from qfoto.metadata import Reading, Tags
from qfoto.parallel import Gone, Workers
from qfoto.source import Photo

KINDS = ("photo", "video")
BATCH = 8  # photos a worker takes at a time, and one transaction in the database
INCOMING = "incoming"
NO_VIDEOS = "a video, and this library takes none in"

Progress = Callable[[int, int, str], None]
FULL = {errno.ENOSPC, errno.EDQUOT, errno.EROFS}


@dataclass
class Outcome:
    """How one file ended."""

    source: Path
    outcome: str  # transferred, skipped or failed
    action: str = ""  # copy, move or convert
    destination: str = ""  # from the Master Folder
    renamed: bool = False
    reason: str = ""
    sha256: str = ""
    taken: str = ""  # as much of the date as the photo says; of one that came in, or would
    clip: bool = False  # a video that came in, or would, as the clip of a Live Photo


@dataclass
class Result:
    """How an import ended."""

    source: Path
    outcomes: list[Outcome] = field(default_factory=list)
    log: Path | None = None
    import_id: int | None = None
    dry_run: bool = False
    stopped: bool = False
    originals_left: list[Path] = field(default_factory=list)  # converted, so left where they are
    videos_waiting: int = 0  # taken in without a picture, because FFmpeg is not installed
    not_drawn: list[tuple[str, str]] = field(default_factory=list)  # which has none, and why

    def of(self, outcome: str) -> list[Outcome]:
        return [one for one in self.outcomes if one.outcome == outcome]

    @property
    def clips(self) -> int:
        """How many of those that came in, or would, are the clips of Live Photos."""
        return sum(one.clip for one in self.of("transferred"))

    @property
    def videos_left(self) -> int:
        """How many videos were left, or would be, as none are taken in."""
        return sum(one.reason == NO_VIDEOS for one in self.of("skipped"))

    @property
    def failed_or_stopped(self) -> bool:
        return self.stopped or bool(self.of("failed"))

    @property
    def reasons(self) -> dict[str, int]:
        """Why files were skipped, and how many for each reason."""
        return dict(Counter(one.reason.split(" of ")[0] for one in self.of("skipped")))


@dataclass
class _Known:
    """A photo the library has."""

    photo_id: int
    path: str
    trashed: bool


@dataclass
class _Ready:
    """A photo copied, checked and read, waiting to be given its place."""

    photo: Photo
    file: Path  # our copy
    sha256: str  # of the source
    held: str  # of what the library will hold
    stat: os.stat_result
    sidecars: list[Path] = field(default_factory=list)
    converted_from: str | None = None
    reading: Reading = field(default_factory=Reading)
    thumbnails: tuple[Path, Path] | None = None  # ours, large and small
    not_drawn: str | None = None  # why there are none


@dataclass
class _Marked:
    """A photo that is to come in, and what it was when it was looked at."""

    photo: Photo
    stat: os.stat_result
    sha256: str
    name: str = ""  # what our copy is called


@dataclass(frozen=True)
class _How:
    """What the workers need to know of the import."""

    config: config.Config
    incoming: Path
    pretend: bool
    videos: bool  # FFmpeg is there, to make their pictures


def take_in(
    library: Library,
    source: Path | str,
    *,
    move: bool | None = None,
    videos: bool | None = None,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Result:
    """Take in every photo and video of a folder. `move` and `videos` are the library's own settings
    unless said."""
    find()
    with index.keeping(library) as changes:
        changes.photos |= live.tie(library, workers=workers, cancelled=cancelled)
        intake = _Intake(library.root, library.config, library.database, move, videos)
        intake.changed = changes.photos
        try:
            intake.empty_incoming()
            result = intake.run(Path(source), workers, progress, cancelled)
        finally:
            intake.empty_incoming()
        changes.photos |= live.tie(library, workers=workers, cancelled=cancelled)
        if changes:
            live.save(library)
            albums.follow(library, changes.photos)
        faces.refresh(library, workers=workers, progress=progress, cancelled=cancelled)
    return result


def dry_run(
    root: Path | str,
    source: Path | str,
    *,
    move: bool | None = None,
    videos: bool | None = None,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Callable[[], bool] = lambda: False,
    **settings: Any,
) -> Result:
    """What `take_in` would do. Writes nothing; the library need not exist yet."""
    find()
    root = Path(root)
    if not Library.exists(root):
        Library.check_free(root)
        settled = config.new(**settings)
        return _Intake(root.resolve(), settled, None, move, videos, pretend=True).run(
            Path(source), workers, progress, cancelled
        )
    with Library.open(root, read_only=True) as library:
        intake = _Intake(library.root, library.config, library.database, move, videos, pretend=True)
        return intake.run(Path(source), workers, progress, cancelled)


class _Intake:
    def __init__(
        self,
        root: Path,
        settings: config.Config,
        database: sqlite3.Connection | None,
        move: bool | None,
        videos: bool | None,
        pretend: bool = False,
    ) -> None:
        self.root = root
        self.config = settings
        self.database = database
        self.move = move
        self.videos = settings.videos if videos is None else videos
        self.pretend = pretend
        self.incoming = root / FOLDER / INCOMING
        self.ffmpeg = video.find()
        self.how = _How(settings, self.incoming, pretend, self.ffmpeg is not None)
        self.numbers = count(1)
        self.changed: set[int] = set()  # the photos written, for the gallery
        self.here: dict[str, _Known] = {}  # by original fingerprint, and by what the file is now
        self.gone: dict[str, int] = {}  # photos that are missing, by the same
        self.paths: set[str] = set()  # every path in the database, without regard to case
        self.strangers: dict[Path, list[Path]] = {}  # files the database does not know, by folder
        # The photos a clip may belong to: by the phone's mark, and those of this import by their name.
        self.marked: dict[str, int] = {}
        self.named: dict[tuple[Path, str], dict[int, live.Said]] = defaultdict(dict)
        # When no videos are taken in: how large those are that are here from before, and the sidecars that
        # belong to one that comes, also when a photo has the same.
        self.sizes: set[int] = set()
        self.theirs: set[Path] = set()
        if database is not None:
            if not self.videos:
                ask = "SELECT file_size_bytes FROM cx_photo WHERE media_kind = 'video'"
                self.sizes = {size for (size,) in database.execute(ask)}
            self.marked = live.owners(database)
            for photo_id, path, original, held, missing, trashed in database.execute(
                "SELECT photo_id, file_path, original_sha256, file_sha256, missing_since IS NOT NULL,"
                " trashed_at IS NOT NULL FROM cx_photo ORDER BY photo_id DESC"
            ):
                self.paths.add(path.casefold())
                if missing:
                    self.gone[original] = self.gone[held] = photo_id
                else:
                    self.here[original] = self.here[held] = _Known(photo_id, path, bool(trashed))

    def empty_incoming(self) -> None:
        shutil.rmtree(self.incoming, ignore_errors=True)

    # --- the run ---

    def run(
        self,
        source: Path,
        workers: int | None,
        progress: Progress | None,
        cancelled: Callable[[], bool],
    ) -> Result:
        found = sources.look(source, self.config, self.root)
        self.result = Result(found.folder, dry_run=self.pretend)
        self.log = Log(self.root / FOLDER / "logs", "import")
        total, done = len(found.photos), 0
        # The photos first, so that every one is known when a video comes that may be its clip.
        kinds = [[one for one in found.photos if one.kind.media == kind] for kind in KINDS]
        if not self.videos:
            self.theirs = {beside for one in kinds[-1] for beside in one.sidecars}
        self._tell([Outcome(path, "failed", reason=why) for path, why in found.failed])
        self._tell([Outcome(path, "skipped", reason=why) for path, why in found.left])
        if not self.pretend and found.photos:
            self.incoming.mkdir(parents=True, exist_ok=True)
        try:
            with Workers(workers) as self.workers:
                self.workers.expect(total)
                for number, photos in enumerate(kinds):
                    if done < sum(map(len, kinds[:number])):
                        break  # stopped
                    for batch in self.workers.in_order(self._prepare, _batches(photos), cancelled):
                        self._finish(batch)
                        done += len(batch)
                        if progress is not None:
                            progress(done, total, str(batch[-1][0].path))
                self.result.stopped = done < total
        finally:
            self._end()
        return self.result

    def _end(self) -> None:
        if self.result.import_id is not None:
            assert self.database is not None
            with self.database:
                self.database.execute(
                    "UPDATE cx_import SET finished_at = ? WHERE import_id = ?",
                    (now(), self.result.import_id),
                )
        self.log.close()
        self.result.log = self.log.path

    def _tell(self, outcomes: list[Outcome]) -> None:
        self.result.outcomes += outcomes
        if self.pretend:
            return
        for one in outcomes:
            self.log.add(
                source=str(one.source),
                action=one.action,
                destination=one.destination,
                renamed="yes" if one.renamed else "",
                outcome=one.outcome,
                reason=one.reason,
                sha256=one.sha256,
            )
        self.log.flush()

    def _moves(self, photo: Photo) -> bool:
        if self.move is not None:
            return self.move
        return self.config.for_kind(photo.kind.media)[1] == "move"

    # --- on the workers' threads: most of the work is done in their processes ---

    def _prepare(self, photos: list[Photo]) -> list[tuple[Photo, _Ready | Outcome]]:
        """Copy, check and read a few photos."""
        try:
            return self._prepare_all(photos)
        except Gone as error:  # one of them was too much for it: which?
            if len(photos) == 1:
                return [(photos[0], self._failed(photos[0], error))]
            return [one for photo in photos for one in self._prepare([photo])]

    def _prepare_all(self, photos: list[Photo]) -> list[tuple[Photo, _Ready | Outcome]]:
        done: dict[Path, _Ready | Outcome] = {}
        wanted: list[_Marked] = []
        if not self.videos and photos[0].kind.media == "video":  # (a batch is of one kind)
            done = self._without_photo(photos)
        those = [photo for photo in photos if photo.path not in done]
        for photo, one in zip(those, self.workers.do(_mark, those) if those else []):
            if isinstance(one, Exception):
                done[photo.path] = self._failed(photo, one)
            elif self.config.duplicates == "skip" and one.sha256 in self.here:
                done[photo.path] = self._duplicate(photo, one.sha256)
            else:
                # (a worker may outlive a qfoto that was killed: its files are never the next one's)
                one.name = f"{os.getpid()}-{next(self.numbers)}"
                wanted.append(one)
        if wanted:
            for one, ready in zip(wanted, self.workers.do(_make_ready, wanted, self.how)):
                if isinstance(ready, Exception):
                    ready = self._failed(one.photo, ready)
                done[one.photo.path] = ready
        return [(photo, done[photo.path]) for photo in photos]

    def _without_photo(self, videos: list[Photo]) -> dict[Path, _Ready | Outcome]:
        """The videos that are no clip of a photo: they stay where they are, and are not even copied. One
        that the library has from before is there already."""
        left = [
            video
            for video, says in zip(videos, self.workers.do(_glance, videos, self.how))
            if self._owner(video, live.of(says, 0)) is None
        ]
        done: dict[Path, _Ready | Outcome] = {
            one.path: Outcome(one.path, "skipped", reason=NO_VIDEOS) for one in left
        }
        alike = [one for one in left if _size(one.path) in self.sizes]
        for one, marked in zip(alike, self.workers.do(_mark, alike) if alike else []):
            if isinstance(marked, _Marked) and marked.sha256 in self.here:
                done[one.path] = self._duplicate(one, marked.sha256)
        return done

    def _failed(self, photo: Photo, error: Exception) -> Outcome:
        if isinstance(error, OSError) and error.errno in FULL:
            raise QfotoError(
                f"{self.root} cannot take any more: {error.strerror}. Everything taken in so far is"
                " safe; make room, then run the same import again."
            ) from error
        why = (error.strerror if isinstance(error, OSError) else None) or str(error)
        return Outcome(photo.path, "failed", reason=why)

    def _duplicate(self, photo: Photo, sha256: str) -> Outcome:
        known = self.here[sha256]
        reason = f"duplicate of {known.path}" + (" (in the trash)" if known.trashed else "")
        return Outcome(photo.path, "skipped", reason=reason, sha256=sha256)

    # --- on one thread ---

    def _finish(self, batch: list[tuple[Photo, _Ready | Outcome]]) -> None:
        """Give each photo its place and its rows; then, in a move, remove the originals."""
        outcomes: list[Outcome] = []
        remove: list[tuple[Outcome, _Ready]] = []
        if self.database is not None and not self.pretend:
            self.database.execute("BEGIN")
        try:
            self._settle_all(batch, outcomes, remove)
        finally:
            if self.database is not None and not self.pretend:
                self.database.commit()
        if self.database is not None and not self.pretend:
            for outcome, one in remove:
                self._remove_original(outcome, one)
            for (photo, _), outcome in zip(batch, outcomes):
                if outcome.reason.startswith("duplicate of ") and self._moves(photo):
                    self._remove_duplicate(photo, outcome)
        self._tell(outcomes)

    # --- the clips of Live Photos ---

    def _note(self, photo: Photo, said: live.Said) -> None:
        """A photo that is in the library now: a clip that comes after it may be its own."""
        self.named[_name(photo)][said.photo_id] = said
        if said.mark:
            self.marked.setdefault(said.mark, said.photo_id)

    def _owner(self, video: Photo, said: live.Said) -> int | None:
        """The photo whose clip a video is; None when it is a video."""
        if said.mark in self.marked:
            return self.marked[said.mark]
        named = list(self.named.get(_name(video), {}).values())
        return named[0].photo_id if len(named) == 1 and live.alike(named[0], said) else None

    def _meet(self, photo: Photo, sha256: str) -> None:
        """One that the library has already: a photo may be waiting for its clip, or a clip for its
        photo, from before both were known to belong together."""
        known = self.here[sha256]
        if self.database is None or known.photo_id <= 0 or known.trashed:
            return
        said = live.said(self.database, known.photo_id)
        if photo.kind.media == "photo":
            self._note(photo, said)
        elif not self.pretend:
            owner = self._owner(photo, said)
            if owner is not None and live.give(self.database, known.photo_id, owner):
                self.changed |= {known.photo_id, owner}

    def _settle_all(
        self,
        batch: list[tuple[Photo, _Ready | Outcome]],
        outcomes: list[Outcome],
        remove: list[tuple[Outcome, _Ready]],
    ) -> None:
        for photo, one in batch:
            if isinstance(one, Outcome):
                outcome = one
                if outcome.sha256 in self.here:
                    self._meet(photo, outcome.sha256)
            elif self.config.duplicates == "skip" and one.sha256 in self.here:
                outcome = self._duplicate(photo, one.sha256)  # of one taken in a moment ago
                self._meet(photo, one.sha256)
            else:
                outcome = self._settle(one)
                if outcome.outcome == "transferred":
                    if one.converted_from:
                        self.result.originals_left.append(photo.path)
                    elif self._moves(photo):
                        remove.append((outcome, one))
            outcomes.append(outcome)

    def _settle(self, one: _Ready) -> Outcome:
        photo, kind = one.photo, one.photo.kind.media
        original = one.sha256 if one.converted_from else one.reading.original or one.sha256
        called, _ = self.config.for_kind(kind)
        own_name = photo.path.name if not one.converted_from else photo.path.stem + ".jpg"
        name = naming.name(one.reading.date, own_name, original, called)
        folder = self.root / naming.folder(one.reading.date, self.config, kind)
        action = "convert" if one.converted_from else "move" if self._moves(photo) else "copy"
        note = f"metadata unreadable: {one.reading.error}" if one.reading.unreadable else ""
        taken = one.reading.date.text if one.reading.date else ""
        outcome = Outcome(
            photo.path, "transferred", action, sha256=one.sha256, reason=note, taken=taken
        )
        owner = self._owner(photo, live.of(one.reading, 0)) if kind == "video" else None
        outcome.clip = owner is not None
        if self.pretend:
            photo_id = -next(self.numbers)  # (it has none, and yet its clip is to find it)
            if kind == "photo":
                self._note(photo, live.of(one.reading, photo_id))
            place = next(folder / n for n in naming.choices(name) if not self._is_taken(folder / n))
            self.paths.add(naming.as_stored(place, self.root).casefold())
            self._remember(
                one, original, _Known(photo_id, naming.as_stored(place, self.root), False)
            )
            outcome.destination = naming.as_stored(place, self.root)
            outcome.renamed = place.name != name
            return outcome
        assert self.database is not None
        made: list[Path] = []
        batch = self.result.import_id
        self.database.execute("SAVEPOINT photo")
        try:
            already = self._already_there(folder, name, one.file)
            if already is not None:
                place = already  # an import was stopped after placing it, or a person put it there
                outcome.reason = outcome.reason or "it was there already, and is now in the library"
            else:
                place = naming.place(one.file, folder, name, taken=self._in_database)
                made.append(place)
            sidecars = []
            for file, beside in zip(one.sidecars, photo.sidecars):
                held, new = self._place_sidecar(file, beside, photo.path, place)
                sidecars.append((naming.as_stored(held, self.root), hash_of(held)))
                made += [held] if new else []
            path = naming.as_stored(place, self.root)
            photo_id = self._write(one, path, original, sidecars, owner)
        except BaseException as error:
            self.database.execute("ROLLBACK TO photo")
            self.database.execute("RELEASE photo")
            self.result.import_id = batch  # (its row, if this photo was the first, is gone too)
            for file in made:
                file.unlink(missing_ok=True)
            if isinstance(error, (OSError, QfotoError, sqlite3.Error)):
                return self._failed(photo, error)
            raise
        self.database.execute("RELEASE photo")
        self.paths.add(path.casefold())
        self._remember(one, original, _Known(photo_id, path, False))
        if kind == "photo":
            self._note(photo, live.of(one.reading, photo_id))
        outcome.destination = path
        outcome.renamed = place.name != name and already is None
        return outcome

    def _remember(self, one: _Ready, original: str, known: _Known) -> None:
        for sha256 in (original, one.sha256, one.held):
            self.here.setdefault(sha256, known)

    def _write(
        self,
        one: _Ready,
        path: str,
        original: str,
        sidecars: list[tuple[str, str]],
        owner: int | None,
    ) -> int:
        database, moment = self.database, now()
        assert database is not None
        photo_id = self.gone.pop(one.sha256, None)
        if photo_id is not None:  # it was missing, and here it is again
            rows.set_file(database, self.root, photo_id, path, one.held, moment)
        else:
            if self.result.import_id is None:
                note = str(self.result.source)
                self.result.import_id = rows.new_import(database, "import", note, moment)
            photo_id = rows.add_photo(
                *(database, self.root, path, one.photo.kind.media, one.held, original),
                *(one.converted_from or one.reading.converted_from, self.result.import_id, moment),
            )
            database.execute(
                "UPDATE cx_import SET photos_added = photos_added + 1 WHERE import_id = ?",
                (self.result.import_id,),
            )
        rows.set_reading(database, photo_id, one.reading, moment)
        rows.set_sidecars(database, self.root, photo_id, sidecars)
        if owner is not None:
            live.give(database, photo_id, owner)
            self.changed.add(owner)
        self._place_thumbnails(one, path, photo_id, clip=owner is not None)
        self.changed.add(photo_id)
        return photo_id

    def _place_thumbnails(self, one: _Ready, path: str, photo_id: int, clip: bool) -> None:
        assert self.database is not None
        if clip:
            return  # it is seen as its photo
        if one.thumbnails is None and one.not_drawn is None:
            self.result.videos_waiting += 1
            return
        name, long = thumbnails.name_of(path, photo_id)
        if one.thumbnails is not None:
            for file, place in zip(one.thumbnails, thumbnails.paths(self.root / FOLDER, name)):
                place.parent.mkdir(parents=True, exist_ok=True)
                os.replace(file, place)
        else:
            self.result.not_drawn.append((path, one.not_drawn or ""))
        rows.set_thumbnails(
            *(self.database, photo_id, thumbnails.VERSION, now(), one.not_drawn),
            name if long else None,
        )

    def _in_database(self, path: Path) -> bool:
        return naming.as_stored(path, self.root).casefold() in self.paths

    def _is_taken(self, path: Path) -> bool:
        return self._in_database(path) or os.path.lexists(path)

    def _already_there(self, folder: Path, name: str, file: Path) -> Path | None:
        """A file with these very bytes, where this photo would go, that the database does not know."""
        if folder not in self.strangers:
            names = os.listdir(folder) if folder.is_dir() else []
            files = [folder / one for one in names if not one.startswith(".")]
            self.strangers[folder] = [one for one in files if not self._in_database(one)]
        stem, extension = os.path.splitext(name)
        for one in self.strangers[folder]:
            alike = naming.second_of(one.name) or one.stem.rstrip("0123456789").rstrip()
            wanted = naming.second_of(name) or stem.rstrip("0123456789").rstrip()
            if alike != wanted or one.suffix.lower() != extension.lower() or not one.is_file():
                continue
            if one.stat().st_size == file.stat().st_size and filecmp.cmp(one, file, shallow=False):
                self.strangers[folder].remove(one)
                return one
        return None

    def _place_sidecar(
        self, file: Path, beside: Path, source: Path, place: Path
    ) -> tuple[Path, bool]:
        """Put a sidecar beside its photo, under the photo's new name; says whether it is new."""
        whole = beside.stem.lower() == source.name.lower()
        for name in ([] if whole else [f"{place.stem}.xmp"]) + [f"{place.name}.xmp"]:
            target = place.with_name(name)
            if target.exists() and filecmp.cmp(file, target, shallow=False):
                return target, False
            if not target.exists():
                return naming.place(file, place.parent, name), True
        raise QfotoError(f"there is another sidecar called {place.name}.xmp")

    def _remove_original(self, outcome: Outcome, one: _Ready) -> None:
        """The copy is checked and recorded: the original may go, unless it has changed since."""
        try:
            if changed(one.photo.path, one.stat):
                outcome.reason = "the original changed after it was copied, so it was left"
                return
            for beside in one.photo.sidecars:  # first: a sidecar alone would not be taken up again
                if not self._is_a_videos(beside, one.photo):
                    beside.unlink(missing_ok=True)
            one.photo.path.unlink()
        except OSError as error:
            outcome.reason = f"the original could not be removed: {error.strerror}"

    def _is_a_videos(self, sidecar: Path, photo: Photo) -> bool:
        """Whether a photo's sidecar is that of a video too, which may be left where it is."""
        return photo.kind.media == "photo" and sidecar in self.theirs

    def _remove_duplicate(self, photo: Photo, outcome: Outcome) -> None:
        """In a move, a duplicate goes too, once its bytes are compared with the photo kept."""
        if photo.kind.convert:
            return
        kept = self.root / self.here[outcome.sha256].path
        try:
            if not filecmp.cmp(photo.path, kept, shallow=False):
                outcome.reason += ", which has changed since, so the original was left"
                return
            for beside in photo.sidecars:
                if self._is_a_videos(beside, photo):
                    continue
                for name in (f"{kept.name}.xmp", f"{kept.stem}.xmp"):
                    ours = kept.with_name(name)
                    if ours.is_file() and filecmp.cmp(beside, ours, shallow=False):
                        beside.unlink()
                        break
            photo.path.unlink()
            outcome.reason += "; the original was removed"
        except OSError as error:
            outcome.reason += f"; the original was left: {error.strerror}"


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return -1


# --- in the workers' processes ---


def _mark(photos: list[Photo], tool: Exiftool) -> list[_Marked | Exception]:
    """Take the fingerprint of a few photos."""
    done: list[_Marked | Exception] = []
    for photo in photos:
        try:
            done.append(_Marked(photo, photo.path.stat(), hash_of(photo.path)))
        except OSError as error:
            done.append(error)
    return done


def _glance(videos: list[Photo], how: _How, tool: Exiftool) -> list[Reading]:
    """What a few videos say, read where they are."""
    said = iter(tool.read([path for one in videos for path in (one.path, *one.sidecars)]))
    return [
        metadata.read(
            [Tags(next(said))] + [Tags(next(said), sidecar=True) for _ in one.sidecars],
            *("video", how.config.time_zone, one.path.suffix),
        )
        for one in videos
    ]


def _make_ready(
    wanted: list[_Marked], how: _How, tool: Exiftool
) -> list[_Ready | Outcome | Exception]:
    """Copy or convert a few photos, check the copies, read them and draw their thumbnails."""
    done: list[_Ready | Outcome | Exception] = []
    for marked in wanted:
        try:
            done.append(_bring(marked, how, tool))
        except (OSError, QfotoError) as error:
            done.append(error)
    ready = [one for one in done if isinstance(one, _Ready)]
    read = iter(tool.read([path for one in ready for path in (one.file, *one.sidecars)]))
    for one in ready:
        files = [Tags(next(read))] + [Tags(next(read), sidecar=True) for _ in one.sidecars]
        extension = "jpg" if one.converted_from else one.photo.path.suffix
        one.reading = metadata.read(files, one.photo.kind.media, how.config.time_zone, extension)
        if not how.pretend:
            _draw(one, how, tool)
    return done


def _bring(marked: _Marked, how: _How, tool: Exiftool) -> _Ready | Outcome:
    photo, before, sha256 = marked.photo, marked.stat, marked.sha256
    path = photo.path
    if photo.kind.convert and convert.way(path, photo.kind, tool) is None:
        return Outcome(path, "skipped", reason=convert.NO_WAY, sha256=sha256)
    converted = convert.type_of(path, photo.kind.content)
    if how.pretend:
        one = _Ready(photo, path, sha256, sha256, before, list(photo.sidecars))
        one.converted_from = converted if photo.kind.convert else None
        return one
    file = _copy(path, how.incoming / f"{marked.name}{path.suffix}")
    if hash_of(file) != sha256 or changed(path, before):
        raise QfotoError("it changed while it was being copied")
    sidecars = [
        _copy(beside, how.incoming / f"{marked.name}-{place}.xmp")
        for place, beside in enumerate(photo.sidecars, 1)
    ]
    if not photo.kind.convert:
        return _Ready(photo, file, sha256, sha256, before, sidecars)
    jpeg = file.with_suffix(".converted.jpg")
    convert.to_jpeg(file, photo.kind, sha256, jpeg, sidecars, tool)
    file.unlink()
    one = _Ready(photo, jpeg, sha256, hash_of(jpeg), before, sidecars)
    one.converted_from = converted
    return one


def _copy(path: Path, file: Path) -> Path:
    shutil.copyfile(path, file)
    shutil.copystat(path, file)
    os.chmod(file, 0o644)
    return file


def _draw(one: _Ready, how: _How, tool: Exiftool) -> None:
    """Draw the thumbnails. A photo that has none comes in all the same."""
    kind = one.photo.kind
    if kind.media == "video" and not how.videos:
        return  # they wait for a scan once it is installed
    try:
        drawn = thumbnails.draw(one.file, "jpg" if one.converted_from else kind.content, tool)
    except (OSError, QfotoError) as error:
        one.not_drawn = thumbnails.said(error)
        return
    large, small = one.file.with_suffix(".large"), one.file.with_suffix(".small")
    large.write_bytes(drawn.large)
    small.write_bytes(drawn.small)
    one.thumbnails = (large, small)
    if one.reading.values.get("cx_width"):  # what the decoder says counts
        one.reading.values["cx_width"], one.reading.values["cx_height"] = drawn.size


def hash_of(path: Path) -> str:
    """A file's SHA-256."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while piece := file.read(1 << 20):
            digest.update(piece)
    return digest.hexdigest()


def changed(path: Path, before: os.stat_result) -> bool:
    after = path.stat()
    return (after.st_size, after.st_mtime_ns) != (before.st_size, before.st_mtime_ns)


def _name(photo: Photo) -> tuple[Path, str]:
    """What a Live Photo and its clip have in common: `IMG_0001`, in one folder."""
    return photo.path.parent, photo.path.stem.casefold()


def _batches(photos: list[Photo]) -> Iterator[list[Photo]]:
    remaining = iter(photos)
    while batch := list(islice(remaining, BATCH)):
        yield batch
