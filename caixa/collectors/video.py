"""The Video importer: music videos and home videos into the box's `Video/`, through qvideo (Istanbul/QVideo, D32). What
it has in common with the other importer of vaults is in `caixa.vaults.importer`.

No file is renamed: a video is filed by what its name says, under the name it has.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Optional, Sequence

from caixa.collectors.base import CollectorInfo
from caixa.collectors.inputs import InputError
from caixa.vaults.importer import NAMED, Into, VaultImporter, VaultSteps, options_schema
from caixa.vaults.names import plural
from caixa.video import VIDEO

COLLECTOR = "video"
#: Where qvideo files what does not say whose it is, or when it was.
UNSORTED, UNDATED = "Unsorted", "Undated"
HOW_TO_EXPORT = (
    "Point Caixa at a folder. A qvideo vault comes in whole, by its name and its purpose: its videos, artists or days, tags, "
    "playlists, stars, plays, texts and pictures. A folder with several vaults in it brings all of them. Any other folder "
    "becomes a vault, or adds to one that the box has. Music videos are named [Artist] [Title] [Year].mp4 and filed by artist; "
    "home videos (YYYY-MM-DD) HH-MM-SS [Tag Name].mp4, filed by year. No file is renamed or converted, and one that is there "
    "already is not brought in twice. The files are copied, and each copy is checked."
)
INTO = "For a folder that is no vault: new:entertainment or new:home for a new vault, or in: and a vault's name."


class VideoSteps(VaultSteps):
    SAID = {
        "reading": ("reading", "Reading: {done} of {total} files"),
        "comparing": ("comparing", "Comparing with what is there: {done} of {total} files"),
        "copying": ("copying", "{done} of {total}"),
        "moving": ("copying", "{done} of {total}"),
        "making pictures": ("stills", "Pictures: {done} of {total} videos"),
        "measuring": ("measuring", "How loud each is: {done} of {total}"),
        "looking up": ("looking-up", "{done} of {total}"),
    }


class Video(VaultImporter):
    vaults = VIDEO
    steps = VideoSteps
    info = CollectorInfo(
        id=COLLECTOR,
        name="Video",
        platform="video",
        inputs=("folder",),
        how_to_export=HOW_TO_EXPORT,
        options_schema=options_schema(VIDEO.folder, INTO, "its page"),
    )
    which = (
        "Is it entertainment, such as music videos, by artists, or are they home videos, by day?"
    )
    which_one = "Are these home videos, or entertainment, such as music videos?"
    offered = {
        "entertainment": "A new vault of entertainment, such as music videos",
        "home": "A new vault of home videos",
    }
    known = ("there already", "the same as")
    none_in = "There are no videos in {source} that can come in."

    def _names(self, purpose: str, source: Path) -> tuple[str, ...]:
        return ({"entertainment": "Music Videos", "home": "Home Videos"}[purpose], source.name)

    def _new_parts(self, new: Sequence[Any], into: Into) -> list[str]:
        by = {one.by for one in new if one.by}
        parts = [plural(len(by), *into.words["centre"])] if by else []
        return [*parts, plural(len(new), *into.words["video"])]

    def _new_lines(self, new: Sequence[Any], into: Into) -> list[str]:
        tags = Counter(tag for one in new for tag in dict.fromkeys(one.tagged))
        if not tags:
            return []
        some = [tag for tag, _many in tags.most_common(2 * NAMED)]
        more = f" and {len(tags) - len(some):,} more" if len(tags) > len(some) else ""
        return [f"With tags, for who and what is in them: {', '.join(some)}{more}."]

    def _bytes(self, found: Any) -> int:
        return int(found.bytes)

    def _own_notes(self, found: Any, into: Into, would: bool) -> list[str]:
        new, notes = found.of("transferred"), []
        loose = sum(one.destination.startswith(f"{UNSORTED}/") for one in new)
        if loose:
            notes.append(
                f"{plural(loose, 'does not say', 'do not say')} whose {'it is' if loose == 1 else 'they are'}: in the folder "
                f"{UNSORTED}, until {'its name does' if loose == 1 else 'their names do'}."
            )
        undated = sum(one.destination.startswith(f"{UNDATED}/") for one in new)
        if undated:
            notes.append(
                f"{plural(undated, 'has', 'have')} no date: in the folder {UNDATED}, until {'it has' if undated == 1 else 'they have'} one."
            )
        numbered = sum(one.renamed for one in new)
        if numbered:
            notes.append(
                f"{plural(numbered, 'gets', 'get') if would else plural(numbered, 'has', 'have')} a number behind the name, as "
                f"another there is called the same."
            )
        unplayed = sum(one.plays == "no" for one in new)
        if unplayed:
            notes.append(
                f"{plural(unplayed, 'is', 'are')} of a kind that browsers do not play. {'It is' if unplayed == 1 else 'They are'} on "
                "the page, and served, it opens them in this computer's own player."
            )
        for one in found.of("skipped"):
            if one.tags:
                notes.append(
                    f"{one.source.name} stays, as the same video is there as {one.destination}, but its name has a tag that the "
                    f"other lacks: {', '.join(one.tags)}."
                )
        return notes

    def _reasons(self, found: Any) -> dict[str, int]:
        words = {"part of the photo": "the clip of a Live Photo, which stays with its photo"}
        return {
            words.get(reason, reason): len(them)
            for reason, them in found.reasons.items()
            if reason not in self.known
        }

    def came_whole(self, root: Path, workers: Optional[int], steps: VaultSteps) -> list[str]:
        return self.prepare(root, workers, steps)  # (at once done, when it has all of its pictures)

    def prepare(self, root: Path, workers: Optional[int], steps: VaultSteps) -> list[str]:
        """The still of each video that has none yet, what is shown when the pointer is on it, and how loud each is."""
        try:
            with VIDEO.errors():
                made = VIDEO.when_free(
                    VIDEO.commands.prepare,
                    root,
                    workers=workers,
                    progress=steps.of,
                    cancelled=steps.stopped,
                )
        except InputError as error:
            return [
                f"The videos have no pictures yet ({error.summary}). Scan the vault in Settings once that is put right."
            ]
        steps.check()
        if made.failed:
            return [f"FFmpeg can show no picture of {plural(made.failed, 'video', 'videos')}."]
        return []


def collectors() -> list[Video]:
    return [Video()]


__all__ = ["COLLECTOR", "Video", "VideoSteps", "collectors"]
