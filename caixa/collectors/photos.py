"""The Photos importer: a folder of photos and videos into the box's `Photos/`, through qfoto
(Istanbul/Phase1-QfotoIntegration, D3, D4, D7).

qfoto does the work: it copies each photo (or moves it, when asked) under the date it was taken, checks
the copy, reads what the photo says about itself, and draws its gallery. This file says where, asks a
person what qfoto needs to know, and tells them what came of it. A preview is qfoto's dry run.

Videos go to the box's home videos in `Video/`, through qvideo, in the same import (Istanbul/QVideo, D45): qfoto
takes in the photos and the clips of Live Photos, and says which videos it left. A qfoto library that comes in
whole brings its videos, which then move as those of a box from before do (`caixa.photos.videos`).
"""

from __future__ import annotations

import shutil
import tempfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterator, Mapping, Optional, Sequence

from caixa import photos, requirements
from caixa.box import Box
from caixa.collectors.base import Asked, Cancelled, CollectorInfo, Preview, Progress, RunResult
from caixa.collectors.inputs import InputError
from caixa.parallel import MOST_WORKERS
from caixa.vaults.kinds import importer
from caixa.vaults.names import gone
from caixa.video import VIDEO

if TYPE_CHECKING:
    from qfoto.commands import About, Result

COLLECTOR = "photos"
#: How many files that could not be taken in are named; the rest are counted.
NAMED = 5
HOW_TO_EXPORT = (
    "Point Caixa at a folder of photos and videos: a card or a camera's folder, a folder you keep them "
    "in, or one that a photo program exported to. Every folder inside it is looked through. Each photo is "
    "copied into the box under the date it was taken, with everything written in it: places, captions, "
    "tags, people and faces. HEIC, RAW and TIFF photos come in as JPEG. Videos go to the home videos of the "
    "box, as they are; the clip of a Live Photo stays with its photo. What is in the box already "
    "is not brought in twice. To keep what a photo program knows, export the originals with their metadata "
    "(or with XMP sidecars)."
)
MOVE = (
    "Each photo and video is DELETED from its folder once its copy in the box is checked, so the box then holds the "
    "only copy of it. HEIC, RAW and TIFF photos stay where they are, as they come in converted. An import "
    "like this cannot be undone."
)
OPTIONS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "move": {
            "type": "boolean",
            "default": False,
            "title": "Move the photos into the box, instead of copying them",
            "description": MOVE,
        },
        "videos_into": {
            "type": "string",
            "title": "Where the videos go",
            "description": "Which of the box's home videos, when it has several. Without any, a new vault is made for them.",
        },
        "workers": {
            "type": "integer",
            "minimum": 1,
            "maximum": MOST_WORKERS,
            "title": "Workers",
            "description": "Photos read at once (default: the box's Workers setting).",
        },
    },
    "additionalProperties": False,
}


def _plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def size(count: float) -> str:
    """Bytes as a person says them."""
    for unit in ("bytes", "KB", "MB", "GB"):
        if count < 1000:
            return f"{count:,.0f} {unit}" if unit in ("bytes", "KB") else f"{count:,.1f} {unit}"
        count /= 1000
    return f"{count:,.1f} TB"


@contextmanager
def qfoto_errors() -> Iterator[None]:
    """What qfoto says a person can put right, as Caixa's importers say it."""
    from qfoto.commands import QfotoError

    try:
        yield
    except QfotoError as error:
        first, *rest = str(error).splitlines()
        raise InputError(first, rest) from error


class Steps:
    """qfoto's progress, told as an import's steps; and a person's Stop, told to qfoto, which ends the
    photos in hand and leaves the library whole. `check` then raises what stopped it.

    qfoto counts each part of its work from the start: `stages` names the parts, in their order.
    """

    def __init__(self, tell: Optional[Callable[[Progress], None]], *stages: tuple[str, str]) -> None:
        self._tell = tell
        self._stages = list(stages)
        self._last = (0, 0)
        self._stop: Optional[BaseException] = None

    def __call__(self, done: int, total: int, name: str) -> None:
        begun = self._last != (0, 0)
        if begun and len(self._stages) > 1 and (done <= self._last[0] or total != self._last[1]):
            self._stages.pop(0)
        self._last = (done, total)
        stage, words = self._stages[0]
        self.say(Progress(stage, done, total, words.format(done=f"{done:,}", total=f"{total:,}")))

    def say(self, step: Progress) -> None:
        if self._tell is not None and self._stop is None:
            try:
                self._tell(step)
            except Cancelled as stop:
                self._stop = stop

    def stopped(self) -> bool:
        return self._stop is not None

    def check(self) -> None:
        if self._stop is not None:
            raise self._stop


class Photos:
    info = CollectorInfo(
        id=COLLECTOR,
        name="Photos",
        platform="photos",
        inputs=("folder",),
        how_to_export=HOW_TO_EXPORT,
        options_schema=OPTIONS_SCHEMA,
    )

    def ask(self, source: Path, box: Optional[Box] = None) -> Asked:
        """Where the videos go is asked of a box that has several places for them."""
        ask = {name: dict(spec) for name, spec in OPTIONS_SCHEMA["properties"].items()}
        names = [one.name for one in _home_videos(box)]
        if len(names) > 1:
            ask["videos_into"] |= {"enum": names, "default": self._into(box, source, {})}
        else:
            del ask["videos_into"]
        return Asked([], {**OPTIONS_SCHEMA, "properties": ask})

    def _into(self, box: Optional[Box], source: Path, options: Mapping[str, Any]) -> str:
        """The home videos of the box that the videos go into: the one that was said, else one that has some of this folder
        already, or the first; "" when it has none."""
        there = _home_videos(box)
        if options.get("videos_into"):
            if box is None or (one := VIDEO.called(box, str(options["videos_into"]))) is None:
                raise gone(str(options["videos_into"]))
            return one.name
        before = [one for one in there if importer(VIDEO).brought(one, Path(source).expanduser())]
        return next((one.name for one in (*before, *there)), "")

    def _for_videos(
        self, box: Optional[Box], source: Path, options: Mapping[str, Any]
    ) -> tuple[str, dict[str, Any]]:
        """Where the videos of a folder of photos go, and what their importer is told."""
        from caixa.photos import videos
        from caixa.vaults.importer import IN, NEW

        into = self._into(box, source, options)
        name = into or videos.new_name(box)
        where = {"into": f"{IN}{into}"} if into else {"into": f"{NEW}{videos.PURPOSE}", "name": name}
        return name, {**where, "move": options.get("move"), "workers": options.get("workers")}

    def _workers(self, box: Optional[Box], options: Mapping[str, Any]) -> Optional[int]:
        if options.get("workers"):
            return int(options["workers"])
        if box is None:
            return None  # (qfoto's own rule: every core but one)
        from caixa import settings

        return int(settings.load(box)["workers"])

    def preview(
        self,
        source: Path,
        options: Mapping[str, Any],
        box: Optional[Box] = None,
        progress: Optional[Callable[[Progress], None]] = None,
    ) -> Preview:
        requirements.check("import photos", ["qfoto"])
        from qfoto import commands

        source = Path(source).expanduser()
        if comes_whole(box, source):
            return self._preview_whole(box, source, options)
        steps = Steps(progress, ("importing", "{done} of {total} photos and videos looked at"))
        steps.say(Progress("looking", message="Looking for photos"))
        nowhere = Path(tempfile.gettempdir()) / "caixa-no-library-here"  # (never made)
        with qfoto_errors():
            found = commands.take_in(
                photos.root(box) if box is not None else nowhere,
                source,
                move=bool(options.get("move")),
                videos=False,
                dry_run=True,
                workers=self._workers(box, options),
                progress=steps,
                cancelled=steps.stopped,
            )
        steps.check()
        new, left = found.of("transferred"), _videos_of(found)
        days = sorted(one.taken[:10] for one in new if one.taken)
        said = Preview(
            items=len(new) - found.clips,
            first=_whole(days[0], False) if days else None,
            last=_whole(max(days, key=lambda day: _whole(day, True)), True) if days else None,
        )
        theirs: Optional[Preview] = None
        if left and VIDEO.installed:
            name, how = self._for_videos(box, source, options)
            theirs = importer(VIDEO).preview_files(source, how, box, left, progress)
            said.about = [_both(said.items, theirs.items, name, "go"), theirs.about[0]]
            if days:
                of = "of" if said.first == said.last else f"from {said.first} to"
                said.about.append(f"Photos: {of} {said.last}.")
            said.about += _of_videos(theirs.about[2:])  # (without the counts, which are said)
            said.items, said.blocked = said.items + theirs.items, theirs.blocked
            if theirs.first and theirs.last:  # (years: they count where the photos have none in them)
                if not said.first or theirs.first < said.first[:4]:
                    said.first = _whole(theirs.first, False)
                if not said.last or theirs.last > said.last[:4]:
                    said.last = _whole(theirs.last, True)
        said.warnings = [
            *self._stays(source),
            *self._notes(found, box, bool(options.get("move")), bool(theirs)),
            *(_of_videos(theirs.warnings) if theirs else _no_qvideo(left)),
        ]
        return said

    def _preview_whole(
        self, box: Optional[Box], source: Path, options: Mapping[str, Any]
    ) -> Preview:
        """What comes with a qfoto library that is brought in as it is (D5)."""
        from qfoto import commands

        move = bool(options.get("move"))
        root = photos.root(box) if box is not None else source.parent / ".caixa-no-library-here"
        with qfoto_errors():
            about = commands.about(source)
            comes = commands.copy_library(source, root, move=move, dry_run=True)
            blocked = ""
            if box is not None and comes.needed > comes.free:
                blocked = (
                    f"There is not enough room for this library: it needs {size(comes.needed)}, and the box's disk "
                    f"has {size(comes.free)} free."
                )
                if not move and commands.copy_library(source, root, move=True, dry_run=True).renamed:
                    blocked += (
                        " To move it into the box needs none, as both are on the same disk: go back and choose that."
                    )
        notes = [
            f"This folder is a qfoto library, and comes in whole: its photos, {_albums(about)}, its "
            "thumbnails, faces and maps. Nothing is read again.",
            f"It takes {size(comes.bytes)}.",
        ]
        if about.undated:
            notes.append(f"{_plural(about.undated, 'is', 'are')} without a date.")
        said = []
        if about.videos and VIDEO.installed:
            from caixa.photos import videos

            into = self._into(box, source, options) or videos.new_name(box)
            said = [_both(about.photos, about.videos, into, "go")]
            with qfoto_errors():
                lists = len(commands.videos(source).albums)
            if lists:
                said.append(
                    f"{_plural(lists, 'album has', 'albums have')} videos: those are a playlist of the same name there."
                )
        if comes.renamed:
            notes.append(
                "The folder itself moves into the box, and will not be where it is now. This import "
                "cannot be undone."
            )
        elif move:
            notes.append(
                "Its files will be deleted from the folder, once every copy is checked. This import "
                "cannot be undone."
            )
        return Preview(
            items=about.photos + about.videos,
            first=_whole(about.first, False) if about.first else None,
            last=_whole(about.last, True) if about.last else None,
            about=said,
            warnings=notes,
            blocked=blocked,
        )

    def _stays(self, source: Path) -> list[str]:
        """What of a qfoto library does not come with its photos, in a box that has some."""
        from qfoto import commands

        if not photos.is_library(source):
            return []
        with qfoto_errors():
            about = commands.about(source)
        return [
            "This folder is a qfoto library, and the box has photos already, so its photos come in "
            f"like those of any folder. {_albums(about, 'Its').capitalize()} do not come with them."
        ]

    def _notes(
        self, found: "Result", box: Optional[Box], move: bool, videos_too: bool
    ) -> list[str]:
        """What a person should know before they say yes. What is about the photos alone says so when videos come, too."""
        new = found.of("transferred")
        notes = _clips(found, "comes in with its", "come in with their")
        known = sum(n for why, n in found.reasons.items() if why.startswith("duplicate"))
        if known:
            notes.append(f"{_plural(known, 'is', 'are')} in the box already, and will not come in twice.")
        undated = sum(1 for one in new if not one.taken)
        if undated:
            notes.append(
                f"{_plural(undated, 'is', 'are')} without a date: filed in Photos/Undated until they have one."
            )
        converted = sum(1 for one in new if one.action == "convert")
        if converted:
            notes.append(
                f"{_plural(converted, 'comes', 'come')} in as JPEG (HEIC, RAW and TIFF). "
                f"Their originals stay where they are."
            )
        bytes_ = sum(_size_of(one.source) for one in new)
        if new:
            room = f"{'The photos' if videos_too else 'They'} take {size(bytes_)}."
            if box is not None:
                free = shutil.disk_usage(box.root).free
                if bytes_ * 1.1 > free:  # (the thumbnails, faces and maps take room too)
                    room += f" The box's disk may not have room for them: {size(free)} is free."
            notes.append(room)
        if move and len(new) > converted:
            notes.append(
                f"The {_plural(len(new) - converted, 'original', 'originals')} {'of the photos ' if videos_too else ''}"
                "will be deleted, each once its copy is checked. This import cannot be undone."
            )
        return notes + self._failed(found)

    def _failed(self, found: "Result") -> list[str]:
        failed = found.of("failed")
        if not failed:
            return []
        said = "; ".join(f"{one.source.name} ({one.reason})" for one in failed[:NAMED])
        more = f"; and {len(failed) - NAMED:,} more" if len(failed) > NAMED else ""
        return [
            f"{_plural(len(failed), 'file', 'files')} could not be read and stay where they are: {said}{more}."
        ]

    def run(
        self,
        box: Box,
        source: Path,
        options: Mapping[str, Any],
        progress: Callable[[Progress], None],
    ) -> RunResult:
        requirements.check("import photos", ["qfoto"])
        from qfoto import commands

        source = Path(source).expanduser()
        move, workers = bool(options.get("move")), self._workers(box, options)
        if comes_whole(box, source):
            return self._run_whole(box, source, options, workers, progress)
        first = not photos.there(box)
        steps = Steps(
            progress,
            ("importing", "{done} of {total} photos and videos"),
            ("faces", "Cutting out the faces: {done} of {total} photos"),
        )
        steps.say(Progress("looking", message="Looking for photos"))
        with qfoto_errors():
            found = photos.when_free(
                commands.take_in,
                photos.root(box),
                source,
                move=move,
                videos=False,
                workers=workers,
                progress=steps,
                cancelled=steps.stopped,
            )
        if first:
            photos.drop_empty(box)
        if photos.there(box):
            photos.tell_readme(box)
        new, there = len(found.of("transferred")) - found.clips, len(found.of("skipped"))
        result = RunResult(inserted=new, unchanged=there, warnings=self._after(found, move))
        if move:
            result.originals_removed = sum(1 for one in found.outcomes if not one.source.exists())
        with box.master() as master:  # (stopped half-way, these are in the box all the same)
            master.finish_import(master.start_import(COLLECTOR, source), new, 0, there)
            master.commit()
        steps.check()
        if left := _videos_of(found):
            self._bring_videos(box, source, left, options, progress, result)
        if photos.there(box):
            result.warnings += update_maps(box, workers, progress)
        return result

    def _bring_videos(
        self,
        box: Box,
        source: Path,
        left: Sequence[Path],
        options: Mapping[str, Any],
        progress: Callable[[Progress], None],
        result: RunResult,
    ) -> None:
        """The videos of the folder go to the home videos."""
        if not VIDEO.installed:
            result.warnings += _no_qvideo(left)
            return
        name, how = self._for_videos(box, source, options)
        try:
            theirs = importer(VIDEO).run_files(box, source, how, left, progress)
        except InputError as error:  # (the photos are in the box)
            result.warnings.append(f"The videos did not come in: {error}")
            return
        result.warnings = [
            _both(result.inserted, theirs.inserted, name, "are"),
            *result.warnings,
            *_of_videos(theirs.warnings),
        ]
        result.videos = theirs.inserted
        result.inserted += theirs.inserted
        result.unchanged += theirs.unchanged
        result.originals_removed += theirs.originals_removed

    def _run_whole(
        self,
        box: Box,
        source: Path,
        options: Mapping[str, Any],
        workers: Optional[int],
        progress: Callable[[Progress], None],
    ) -> RunResult:
        from qfoto import commands

        move = bool(options.get("move"))
        into = self._into(box, source, options)
        steps = Steps(progress, ("importing", "{done} of {total} files"))
        steps.say(Progress("looking", message="Looking at the library"))
        with qfoto_errors():
            came = photos.when_free(
                commands.copy_library,
                source,
                photos.root(box),
                move=move,
                workers=workers,
                progress=steps,
                cancelled=steps.stopped,
            )
        steps.check()
        photos.tell_readme(box)
        about = commands.about(photos.root(box))
        result = RunResult(inserted=about.photos + about.videos)
        if move:
            result.originals_removed = result.inserted if came.renamed else came.originals_removed
        if came.failed:
            said = "; ".join(f"{name} ({why})" for name, why in came.failed[:NAMED])
            more = f"; and {len(came.failed) - NAMED:,} more" if len(came.failed) > NAMED else ""
            many = _plural(len(came.failed), "file", "files")
            result.warnings.append(f"{many} could not be copied and stay where they are: {said}{more}.")
        with box.master() as master:
            master.finish_import(master.start_import(COLLECTOR, source), result.inserted, 0, 0)
            master.commit()
        if about.videos and VIDEO.installed:
            from caixa.photos import videos

            went = videos.run(box, into, progress)
            there = went["moved_videos"]
            result.videos = there["videos"]
            result.warnings = [
                _both(about.photos, there["videos"], there["vault"], "are"),
                *result.warnings,
                *_of_videos(went["warnings"]),
            ]
        result.warnings += update_maps(box, workers, progress)
        return result

    def _after(self, found: "Result", move: bool) -> list[str]:
        """What a person should know when it is done."""
        notes = _clips(found, "came in with its", "came in with their")
        undated = sum(1 for one in found.of("transferred") if not one.taken)
        if undated:
            notes.append(f"{_plural(undated, 'is', 'are')} in Photos/Undated, without a date.")
        if move and found.originals_left:
            notes.append(
                f"{_plural(len(found.originals_left), 'original stays where it was', 'originals stay where they were')}"
                ": HEIC, RAW and TIFF photos came in as JPEG."
            )
        if found.videos_waiting:
            notes.append(
                f"{_plural(found.videos_waiting, 'video has', 'videos have')} no picture in the gallery, as "
                "FFmpeg is not installed. Install it, then scan the photos in Settings."
            )
        return notes + self._failed(found)


def _clips(found: "Result", one: str, many: str) -> list[str]:
    """The clips of Live Photos, which are not counted: each is seen and played with its photo."""
    if not found.clips:
        return []
    return [f"{_plural(found.clips, 'clip of a Live Photo ' + one, 'clips of Live Photos ' + many)} photo."]


def _videos_of(found: "Result") -> list[Path]:
    """The videos of a folder, which qfoto left."""
    from qfoto.commands import NO_VIDEOS

    return [one.source for one in found.of("skipped") if one.reason == NO_VIDEOS]


def _both(many: int, videos_: int, vault: str, how: str) -> str:
    """Where the photos and the videos `go`, or `are`."""
    there = f"{_plural(videos_, 'video', 'videos')} {'to' if how == 'go' else 'in'} {VIDEO.folder}/{vault}"
    if not many:
        return f"{there[0].upper()}{there[1:]}."
    verb = ("goes to" if many == 1 else "go to") if how == "go" else ("is in" if many == 1 else "are in")
    return f"{_plural(many, 'photo', 'photos')} {verb} {photos.FOLDER}, and {there}."


def _of_videos(notes: Sequence[str]) -> list[str]:
    begins = ("The ", "They ", "From ", "Of ", "With ")
    return [f"Videos: {one[0].lower() if one.startswith(begins) else one[0]}{one[1:]}" for one in notes]


def _no_qvideo(left: Sequence[Path]) -> list[str]:
    if not left:
        return []
    return [
        f"{_plural(len(left), 'video stays where it is', 'videos stay where they are')}: Caixa needs qvideo for them, which is "
        "not installed. Install it, then run the same import again."
    ]


def _home_videos(box: Optional[Box]) -> list[Path]:
    from caixa.photos import videos

    return videos.vaults(box) if box is not None else []


def comes_whole(box: Optional[Box], source: Path) -> bool:
    """Whether a folder is a qfoto library that the box, which has no photos yet, takes as it is."""
    if not photos.is_library(source):
        return False
    if box is None:
        return True
    return not photos.there(box) and photos.empty(box)


def _albums(about: "About", whose: str = "its") -> str:
    albums = _plural(about.albums, "album", "albums")
    return f"{whose} {albums} and {_plural(about.smart_albums, 'smart album', 'smart albums')}"


def update_maps(
    box: Box, workers: Optional[int], progress: Callable[[Progress], None], again: bool = False
) -> list[str]:
    """Street maps of where the photos were taken, if the library is to have them. Without a network
    there are none, which is said and is no failure: the next import gets them."""
    from qfoto import commands

    root = photos.root(box)
    if not again and not commands.about(root).street_maps:
        return []
    steps = Steps(progress, ("maps", "Street maps: {done} of {total} pieces"))
    steps.say(Progress("maps", message="Looking for street maps of where the photos were taken"))
    steps.check()
    try:
        with qfoto_errors():
            photos.when_free(commands.maps, root, again=again, workers=workers, progress=steps, cancelled=steps.stopped)
    except (InputError, OSError) as error:
        if again:
            raise
        why = error.summary if isinstance(error, InputError) else str(error)
        return [f"The street maps could not be fetched ({why}). The next import, or Update the maps in Settings, gets them."]
    steps.check()
    return []


def _whole(day: str, last: bool) -> str:
    """The first or last day of what may be only a year or a month."""
    if len(day) == 4:
        return f"{day}-12-31" if last else f"{day}-01-01"
    if len(day) == 7:
        if not last:
            return f"{day}-01"
        year, month = int(day[:4]), int(day[5:])
        after = datetime(year + month // 12, month % 12 + 1, 1)
        return f"{day}-{(after - datetime(year, month, 1)).days:02}"
    return day


def _size_of(file: Path) -> int:
    try:
        return file.stat().st_size
    except OSError:
        return 0


def collectors() -> list[Photos]:
    return [Photos()]


__all__ = ["COLLECTOR", "Photos", "Steps", "collectors", "qfoto_errors", "size", "update_maps"]
