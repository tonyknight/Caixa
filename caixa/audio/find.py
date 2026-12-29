"""What is found of a vault of audio in the box's find box: each artist, album and song, or show and episode (see
`caixa.vaults.find`)."""

from __future__ import annotations

from functools import partial
from typing import Any, Iterable

from caixa.audio import AUDIO
from caixa.vaults import find
from caixa.vaults.find import In


def found(one: In) -> Iterable[dict[str, Any]]:
    commands, vault, held = one.kind.commands, one.vault, one.held
    everyone, albums = commands.everyone(vault), commands.albums(vault)
    recordings = commands.recordings(vault)
    shows = any("show" in someone.roles for someone in everyone)
    for someone in everyone:
        if "show" not in someone.roles and "artist" not in someone.roles:
            continue  # (a composer, or one of a cast, is found in the player)
        yield {
            "n": someone.name, "k": "show" if "show" in someone.roles else "artist", "h": one.there(someone.link),
            "s": one.under(AUDIO.counted(held, someone.recordings)), "a": [name for name in someone.names if name != someone.name],
        }  # fmt: skip
    for album in albums:
        yield {
            "n": album.title, "k": "album", "h": one.there(album.link), "w": album.by or "",
            "s": one.under(album.year, AUDIO.counted(held, album.recordings)),
        }  # fmt: skip
    for song in recordings:
        yield {
            "n": song.title, "k": "episode" if shows else "song", "h": one.there(song.link), "w": ", ".join(song.by),
            "s": one.under((song.date or "")[:4]),
        }  # fmt: skip


rows = partial(find.rows_of, AUDIO, found=found)

__all__ = ["found", "rows"]
