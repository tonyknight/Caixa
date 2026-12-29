"""What vaults are called and hold, in a person's words (Istanbul/Phase1-QaudioIntegration, D2, D8)."""

from __future__ import annotations

import unicodedata
from typing import Any, Iterable, Optional

from caixa.collectors.inputs import InputError

#: Signs that one disk or another cannot have in a folder's name.
_NOT_IN_NAMES = '/\\:*?"<>|'
_LONGEST = 100


def plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def listed(some: Iterable[str]) -> str:
    """ "a, b and c"."""
    *first, last = list(some) or [""]
    return f"{', '.join(first)} and {last}" if first else last


def years(about: Any) -> str:
    """The years of what a vault has, by what `commands.about` says of it."""
    if not about.years:
        return ""
    first, last = about.years
    return f"{first}" if first == last else f"{first} to {last}"


def fold(name: str) -> str:
    """A name as a disk that does not tell capitals apart knows it."""
    return unicodedata.normalize("NFC", name).casefold()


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


__all__ = ["fold", "gone", "listed", "plural", "wrong", "years"]
