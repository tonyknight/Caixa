"""The Audio importer: music and spoken word into the box's `Audio/`, through qaudio
(Istanbul/Phase1-QaudioIntegration, D6 to D11). What it has in common with the other importer of vaults is in
`caixa.vaults.importer`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, Sequence

from caixa.audio import AUDIO
from caixa.collectors.base import CollectorInfo
from caixa.collectors.inputs import InputError
from caixa.vaults.importer import Into, VaultImporter, VaultSteps, file_size, options_schema
from caixa.vaults.names import plural

COLLECTOR = "audio"
#: Where qaudio files what has no tags to file it by.
UNSORTED = "Unsorted"
HOW_TO_EXPORT = (
    "Point Caixa at a folder. A qaudio vault comes in whole, by its name and its type: its audio, artists, albums, "
    "playlists, stars, plays, texts and pictures. A folder with several vaults in it brings all of them. Any other folder "
    "of music or of spoken word becomes a vault, or adds to one that the box has: each file is filed by what its tags say, "
    "and one that is there already is not brought in twice. The files are copied, and each copy is checked."
)
INTO = "For a folder that is no vault: new:music or new:spoken for a new vault, or in: and a vault's name."


class AudioSteps(VaultSteps):
    SAID = {
        "reading": ("reading", "Reading: {done} of {total} files"),
        "comparing": ("comparing", "Comparing with what is there: {done} of {total} files"),
        "copying": ("importing", "{done} of {total} files"),
        "moving": ("importing", "{done} of {total} files"),
        "converting": ("converting", "Converting: {done} of {total} files"),
        "making covers": ("covers", "Pictures: {done} of {total}"),
        "measuring": ("measuring", "How loud each is: {done} of {total}"),
        "looking up": ("looking-up", "{done} of {total}"),
    }


class Audio(VaultImporter):
    vaults = AUDIO
    steps = AudioSteps
    info = CollectorInfo(
        id=COLLECTOR,
        name="Audio",
        platform="audio",
        inputs=("folder",),
        how_to_export=HOW_TO_EXPORT,
        options_schema=options_schema(AUDIO.folder, INTO, "the player"),
    )
    which = "Is it music, by artists, or spoken word, such as the episodes of a show?"
    which_one = "Is this music, or spoken word?"
    offered = {"music": "A new vault of music", "spoken": "A new vault of spoken word"}
    known = ("duplicate",)
    none_in = "There is no audio in {source} that can come in."

    def _new_parts(self, new: Sequence[Any], into: Into) -> list[str]:
        by = {one.by for one in new if one.by}
        parts = [plural(len(by), *into.words["centre"])] if by else []
        if albums := {one.album for one in new if one.album}:
            parts.append(plural(len(albums), "album", "albums"))
        return [*parts, plural(len(new), *into.words["recording"])]

    def _bytes(self, found: Any) -> int:
        return sum(file_size(one.source) for one in found.of("transferred"))

    def _own_notes(self, found: Any, into: Into, would: bool) -> list[str]:
        new, notes = found.of("transferred"), []
        loose = sum(one.destination.startswith(f"{UNSORTED}/") for one in new)
        if loose:
            notes.append(
                f"{plural(loose, 'has no tag that says', 'have no tags that say')} whose {'it is' if loose == 1 else 'they are'}: "
                f"in the folder {UNSORTED}, until {'it has' if loose == 1 else 'they have'}."
            )
        converted = sum(one.action == "convert" for one in new)
        if converted:
            comes = ("comes", "come") if would else ("came", "came")
            notes.append(
                f"{plural(converted, *comes)} in converted, so that every browser can play {'it' if converted == 1 else 'them'}. "
                f"{'The original stays where it is' if converted == 1 else 'The originals stay where they are'}."
            )
        return notes

    def prepare(self, root: Path, workers: Optional[int], steps: VaultSteps) -> list[str]:
        """How loud each is, so that all play alike. It needs FFmpeg; without it they play as they are."""
        try:
            with AUDIO.errors():
                heard = AUDIO.when_free(
                    AUDIO.commands.measure,
                    root,
                    workers=workers,
                    progress=steps.of,
                    cancelled=steps.stopped,
                )
        except InputError as error:
            return [
                f"How loud each is could not be heard ({error.summary}). Scan the vault in Settings once that is put right."
            ]
        steps.check()
        if heard.waiting:
            return [
                "How loud each is was not heard, as FFmpeg is not installed. Once it is, scan the vault in Settings."
            ]
        return []


def collectors() -> list[Audio]:
    return [Audio()]


__all__ = ["Audio", "AudioSteps", "COLLECTOR", "collectors"]
