"""Music and spoken word as a domain of the box (Istanbul/Phase1-QaudioIntegration).

`Audio/` in a box is a qaudio library: a folder with vaults in it, each called by its folder's name and with a type of
its own (`Audio/Music/`, `Audio/Old Time Radio/`), and one player above them, `Audio/index.html` (D1, D2). qaudio does
the audio work, and Caixa uses only what it promises other programs (`qaudio.commands`, and the files described in its
guide "Using qaudio from another program"; D5). What Caixa does with vaults is in `caixa.vaults`.

The facts about artists, albums and songs stay in each vault's own database (D4), and nobody in them becomes an identity
of the box (D3).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping, Sequence

from caixa.vaults import INDEX, Vaults
from caixa.vaults.names import plural

if TYPE_CHECKING:
    from caixa.box import Box


class _Audio(Vaults):
    folder = "Audio"
    tool = "qaudio"
    key = "audio"
    things = "audio"
    item = "recording"
    types = {"music": "music", "spoken": "spoken word"}
    words = {
        "music": {"centre": ("artist", "artists"), "recording": ("song", "songs")},
        "spoken": {"centre": ("show", "shows"), "recording": ("episode", "episodes")},
    }
    did = {
        "plays": "listened",
        "stars": "gave stars",
        "playlists": "changed playlists",
        "names": "said who is who",
        "notes": "wrote notes",
    }
    asked_about = "artists and albums"
    play_on = "The audio plays as it is."
    open = ("page", "covers", "playable")
    readme = """\
- `Audio/` holds music and spoken word, in vaults: `Audio/Music/`, say, with an artist, an album and a song in each
  other, or a show and its episodes. Open `Audio/index.html` to search all of it and to play it. What is known about it
  is in each vault's `.qaudio/` (hidden), with a README of its own.
"""
    readme_before = ("- `Video/`", "- `Obsidian/`")

    def write_back(self, box: "Box", vault: Path, back: Any) -> None:
        self.commands.write_links(vault, {}, back)

    def artists(self, vault: Path) -> list[Any]:
        return [one for one in self.commands.everyone(vault) if "artist" in one.roles]

    def write_links(self, box: "Box", vault: Path, links: Mapping[str, Sequence[str]]) -> None:
        self.commands.write_links(vault, links, self.commands.Back(box.name, INDEX))

    def parts(self, about: Any) -> list[str]:
        found = [plural(about.names, *about.words["centre"])] if about.names else []
        if about.albums:
            found.append(plural(about.albums, "album", "albums"))
        return [*found, self.counted(about)]


AUDIO = _Audio()
FOLDER, OWN, SLUG, README, OPEN = AUDIO.folder, AUDIO.own, AUDIO.key, AUDIO.readme, AUDIO.open
root, vaults, within, there, is_vault = (
    AUDIO.root,
    AUDIO.vaults,
    AUDIO.within,
    AUDIO.there,
    AUDIO.is_vault,
)
drop_empty, settle, is_private = AUDIO.drop_empty, AUDIO.settle, AUDIO.is_private
tell_readme, untell_readme = AUDIO.tell_readme, AUDIO.untell_readme

__all__ = [
    "AUDIO", "FOLDER", "OPEN", "OWN", "README", "SLUG", "drop_empty", "is_private", "is_vault", "root", "settle", "tell_readme", "there",
    "untell_readme", "vaults", "within",
]  # fmt: skip
