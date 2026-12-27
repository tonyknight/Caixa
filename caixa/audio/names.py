"""The vaults of a box: what each is, in a person's words, and what a new one may be called (D2, D8)."""

from __future__ import annotations

import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterable, Iterator, Optional, TypeVar

from caixa import audio
from caixa.collectors.inputs import InputError

if TYPE_CHECKING:
    from qaudio.commands import About

    from caixa.box import Box

_T = TypeVar("_T")
#: How long a job waits for a vault that something else has (seconds).
PATIENCE = 10.0
#: The types that come with qaudio, in Caixa's words. A vault may have one that a person described.
TYPES = {"music": "music", "spoken": "spoken word"}
#: And what is in one of these, as qaudio's own description of them has it.
WORDS: dict[str, dict[str, tuple[str, str]]] = {
    "music": {"centre": ("artist", "artists"), "recording": ("song", "songs")},
    "spoken": {"centre": ("show", "shows"), "recording": ("episode", "episodes")},
}
#: Signs that one disk or another cannot have in a folder's name.
_NOT_IN_NAMES = '/\\:*?"<>|'
_LONGEST = 100


@contextmanager
def qaudio_errors() -> Iterator[None]:
    """What qaudio says a person can put right, as Caixa's importers say it."""
    from qaudio.commands import QaudioError

    try:
        yield
    except QaudioError as error:
        first, *rest = str(error).splitlines()
        raise InputError(first, rest) from error


def when_free(work: Callable[..., _T], *of: Any, **how: Any) -> _T:
    """Do a job's work with a vault. qaudio lets one at a time change it, and says so to the next: what has it is mostly
    done in a moment (a star, a song on a playlist), so a job tries again for a while."""
    from qaudio.commands import Busy

    until = time.monotonic() + PATIENCE
    while True:
        try:
            return work(*of, **how)
        except Busy:
            if time.monotonic() > until:
                raise
            time.sleep(0.1)


def plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def listed(some: Iterable[str]) -> str:
    """ "a, b and c"."""
    *first, last = list(some) or [""]
    return f"{', '.join(first)} and {last}" if first else last


def kind(about: "About") -> str:
    """The type of a vault, as in "a vault of music"."""
    return TYPES.get(about.purpose, about.kind)


def songs(about: "About", count: Optional[int] = None) -> str:
    """So many of what the vault has: "6,104 songs", "1 episode"."""
    return plural(about.recordings if count is None else count, *about.words["recording"])


def holds(about: "About", playlists: bool = True) -> str:
    """What is in a vault: "312 artists, 540 albums, 6,104 songs and 12 playlists"."""
    parts = [plural(about.names, *about.words["centre"])] if about.names else []
    if about.albums:
        parts.append(plural(about.albums, "album", "albums"))
    parts.append(songs(about))
    if about.playlists and playlists:
        parts.append(plural(about.playlists, "playlist", "playlists"))
    return listed(parts)


def years(about: "About") -> str:
    if not about.years:
        return ""
    first, last = about.years
    return f"{first}" if first == last else f"{first} to {last}"


def fold(name: str) -> str:
    """A name as a disk that does not tell capitals apart knows it."""
    return unicodedata.normalize("NFC", name).casefold()


def called(box: "Box", name: str) -> Optional[Path]:
    """The vault of the box with this name, in capitals or not."""
    return next((one for one in audio.vaults(box) if fold(one.name) == fold(name)), None)


def same(box: "Box", number: str) -> Optional[Path]:
    """The vault of the box that is this very one, by its lasting mark."""
    from qaudio import commands

    for one in audio.vaults(box):
        try:
            if commands.about(one).id == number:
                return one
        except (commands.QaudioError, OSError):
            continue  # (its database is broken: Settings says so, and can rebuild it)
    return None


def gone(name: str) -> InputError:
    return InputError(f"The box has no vault that is called {name}.")


def wrong(name: str) -> Optional[str]:
    """Why a vault cannot have this name; it is its folder's name, on whatever disk the box is taken to."""
    if not name.strip():
        return "A vault needs a name."
    strange = sorted({sign for sign in name if sign in _NOT_IN_NAMES or ord(sign) < 32})
    if strange:
        return f"A vault's name is its folder's, which cannot have {listed(repr(one)[1:-1] for one in strange)} in it."
    if name.startswith(".") or name.endswith((".", " ")) or name != name.strip():
        return "A vault's name is its folder's: it cannot begin or end with a dot or a space."
    if len(name) > _LONGEST:
        return f"That name is too long for a folder: {_LONGEST} letters are the most."
    return None


__all__ = [
    "PATIENCE", "TYPES", "WORDS", "called", "fold", "gone", "holds", "kind", "listed", "plural", "qaudio_errors", "same", "songs", "when_free",
    "wrong", "years",
]  # fmt: skip
