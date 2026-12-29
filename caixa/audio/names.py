"""The vaults of a box: what each is, in a person's words, and what a new one may be called (D2, D8). What is the same for
every kind of vault is in `caixa.vaults`."""

from __future__ import annotations

from caixa.audio import AUDIO
from caixa.vaults.names import fold, gone, listed, plural, wrong, years

TYPES, WORDS = AUDIO.types, AUDIO.words
called, same, kind, songs, holds = AUDIO.called, AUDIO.same, AUDIO.kind, AUDIO.counted, AUDIO.holds
qaudio_errors, when_free = AUDIO.errors, AUDIO.when_free

__all__ = [
    "TYPES", "WORDS", "called", "fold", "gone", "holds", "kind", "listed", "plural", "qaudio_errors", "same", "songs", "when_free",
    "wrong", "years",
]  # fmt: skip
