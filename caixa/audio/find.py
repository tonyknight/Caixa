"""The box's audio in the box's find box (Phase1-QaudioIntegration, D17): a row for each artist, album and song, or show and
episode, that opens the player there. A result says which vault it is in.

The facts stay in the vaults (D4). What is written here is drawn from them with the index, in its pieces by letter, so that
they are found from the folder too.
"""

from __future__ import annotations

import traceback
from typing import TYPE_CHECKING, Any, Iterable

from caixa import audio, requirements
from caixa.audio import names, pages
from caixa.box import Box

if TYPE_CHECKING:
    from pathlib import Path

    from qaudio.commands import About


def rows(box: Box) -> list[dict[str, Any]]:
    """The find box's rows for the box's vaults (none without audio)."""
    if not audio.there(box) or requirements.missing(["qaudio"]):
        return []
    found: list[dict[str, Any]] = []
    for vault in audio.vaults(box):
        held = pages.about(vault)
        if held is not None and held.recordings:
            found += _of(vault, held)
    return found


def _of(vault: "Path", held: "About") -> Iterable[dict[str, Any]]:
    from qaudio import commands

    at = pages.address(vault.name)

    def there(link: str) -> str:  # (a link in the vault, for the player above them all)
        return f"{at}&{link.partition('#')[2]}"

    def under(*parts: Any) -> str:
        return " · ".join(str(part) for part in (*parts, vault.name) if part)

    try:
        everyone, albums = commands.everyone(vault), commands.albums(vault)
        recordings = commands.recordings(vault)
    except (commands.QaudioError, OSError):
        return
    except Exception:  # whatever it is, the pages are drawn without these rows (the job's log has it)
        traceback.print_exc()
        return
    shows = any("show" in someone.roles for someone in everyone)
    for someone in everyone:
        if "show" not in someone.roles and "artist" not in someone.roles:
            continue  # (a composer, or one of a cast, is found in the player)
        yield {
            "n": someone.name, "k": "show" if "show" in someone.roles else "artist", "h": there(someone.link),
            "s": under(names.songs(held, someone.recordings)), "a": [name for name in someone.names if name != someone.name],
        }  # fmt: skip
    for album in albums:
        yield {
            "n": album.title, "k": "album", "h": there(album.link), "w": album.by or "",
            "s": under(album.year, names.songs(held, album.recordings)),
        }  # fmt: skip
    for song in recordings:
        yield {
            "n": song.title, "k": "episode" if shows else "song", "h": there(song.link), "w": ", ".join(song.by),
            "s": under((song.date or "")[:4]),
        }  # fmt: skip


__all__ = ["rows"]
