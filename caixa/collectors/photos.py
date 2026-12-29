"""The Photos importer: a folder of photos and videos into the box's `Photos/`, through qfoto
(Istanbul/Phase1-QfotoIntegration, D3, D4, D7).

qfoto does the work: it copies each photo (or moves it, when asked) under the date it was taken, checks
the copy, reads what the photo says about itself, and draws its gallery. This file says where, asks a
person what qfoto needs to know, and tells them what came of it. A preview is qfoto's dry run.
"""

from __future__ import annotations

import shutil
import tempfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterator, Mapping, Optional

from caixa import photos, requirements
from caixa.box import Box
from caixa.collectors.base import Cancelled, CollectorInfo, Preview, Progress, RunResult
from caixa.collectors.inputs import InputError
from caixa.parallel import MOST_WORKERS

if TYPE_CHECKING:
    from qfoto.commands import About, Result

COLLECTOR = "photos"
#: How many files that could not be taken in are named; the rest are counted.
NAMED = 5
HOW_TO_EXPORT = (
    "Point Caixa at a folder of photos and videos: a card or a camera's folder, a folder you keep them "
    "in, or one that a photo program exported to. Every folder inside it is looked through. Each photo is "
    "copied into the box under the date it was taken, with everything written in it: places, captions, "
    "tags, people and faces. HEIC, RAW and TIFF photos come in as JPEG. A photo that is in the box already "
    "is not brought in twice. To keep what a photo program knows, export the originals with their metadata "
    "(or with XMP sidecars)."
)
MOVE = (
    "Each photo is DELETED from its folder once its copy in the box is checked, so the box then holds the "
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
                dry_run=True,
                workers=self._workers(box, options),
                progress=steps,
                cancelled=steps.stopped,
            )
        steps.check()
        new = found.of("transferred")
        days = sorted(one.taken[:10] for one in new if one.taken)
        return Preview(
            items=len(new) - found.clips,
            first=_whole(days[0], False) if days else None,
            last=_whole(max(days, key=lambda day: _whole(day, True)), True) if days else None,
            warnings=[*self._stays(source), *self._notes(found, box, bool(options.get("move")))],
        )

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

    def _notes(self, found: "Result", box: Optional[Box], move: bool) -> list[str]:
        """What a person should know before they say yes."""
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
            room = f"They take {size(bytes_)}."
            if box is not None:
                free = shutil.disk_usage(box.root).free
                if bytes_ * 1.1 > free:  # (the thumbnails, faces and maps take room too)
                    room += f" The box's disk may not have room for them: {size(free)} is free."
            notes.append(room)
        if move and len(new) > converted:
            notes.append(
                f"The {_plural(len(new) - converted, 'original', 'originals')} will be deleted, each once its "
                "copy is checked. This import cannot be undone."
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
            return self._run_whole(box, source, move, workers, progress)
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
                workers=workers,
                progress=steps,
                cancelled=steps.stopped,
            )
        photos.tell_readme(box)
        new, there = len(found.of("transferred")) - found.clips, len(found.of("skipped"))
        result = RunResult(inserted=new, unchanged=there, warnings=self._after(found, move))
        if move:
            result.originals_removed = sum(1 for one in found.outcomes if not one.source.exists())
        with box.master() as master:  # (stopped half-way, these are in the box all the same)
            master.finish_import(master.start_import(COLLECTOR, source), new, 0, there)
            master.commit()
        steps.check()
        result.warnings += update_maps(box, workers, progress)
        return result

    def _run_whole(
        self,
        box: Box,
        source: Path,
        move: bool,
        workers: Optional[int],
        progress: Callable[[Progress], None],
    ) -> RunResult:
        from qfoto import commands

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
