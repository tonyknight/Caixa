"""Music videos and home videos as a domain of the box (Istanbul/QVideo).

`Video/` in a box is a qvideo library: a folder with vaults in it, each called by its folder's name and with a purpose of
its own (`Video/Music Videos/`, `Video/Home Videos/`), and one page above them, `Video/index.html` (D30). qvideo does the
work with the videos, and Caixa uses only what it promises other programs (`qvideo.commands`, and the files described in its
guide "Using qvideo from another program"; D31). What Caixa does with vaults is in `caixa.vaults`.

The facts about videos stay in each vault's own database. Artists are nobody of the box's identities; the people in home
videos are (D8, D33).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping, Sequence

from caixa.vaults import Vaults
from caixa.vaults.names import plural

if TYPE_CHECKING:
    from caixa.box import Box


class _Video(Vaults):
    folder = "Video"
    tool = "qvideo"
    key = "video"
    things = "videos"
    item = "video"
    types = {"entertainment": "entertainment", "home": "home videos"}
    words = {
        "entertainment": {"centre": ("artist", "artists"), "video": ("video", "videos")},
        "home": {"centre": ("day", "days"), "video": ("video", "videos")},
    }
    did = {
        "plays": "watched",
        "stars": "gave stars",
        "playlists": "changed playlists",
        "names": "said who is who",
        "tags": "said who and what is in the videos",
        "notes": "wrote notes",
    }
    asked_about = "artists"
    play_on = "The videos play as they are."
    open = ("page", "stills")
    readme = """\
- `Video/` holds music videos and home videos, in vaults: `Video/Music Videos/`, say, with a folder for each artist, or
  `Video/Home Videos/` with one for each year. Every file has the name it came with. Open `Video/index.html` to search all of
  it and to watch it. What is known about it is in each vault's `.qvideo/` (hidden), with a README of its own.
"""
    readme_before = ("- `Obsidian/`",)

    def write_back(self, box: "Box", vault: Path, back: Any) -> None:
        """What a vault that comes says of its people stays: `caixa.video.people` hears it, and writes it anew."""
        self.commands.write_people(vault, self.commands.read_people(vault).people, back)

    def artists(self, vault: Path) -> list[Any]:
        return list(self.commands.artists(vault))

    def write_links(self, box: "Box", vault: Path, links: Mapping[str, Sequence[str]]) -> None:
        self.commands.write_links(vault, links)

    def asks(self, about: Any) -> bool:
        return bool(about.centre == "artist")  # (nobody is ever asked about home videos)

    def parts(self, about: Any) -> list[str]:
        if about.centre == "artist":
            by = [plural(about.artists, *about.words["centre"])] if about.artists else []
            return [*by, self.counted(about)]
        found = [self.counted(about)]
        if about.people:
            found.append(plural(about.people, "person", "people"))
        if about.subjects:
            found.append(plural(about.subjects, "subject", "subjects"))
        return found


VIDEO = _Video()
FOLDER, OWN, SLUG, README, OPEN = VIDEO.folder, VIDEO.own, VIDEO.key, VIDEO.readme, VIDEO.open
root, vaults, within, there, is_vault = (
    VIDEO.root,
    VIDEO.vaults,
    VIDEO.within,
    VIDEO.there,
    VIDEO.is_vault,
)
drop_empty, settle, is_private = VIDEO.drop_empty, VIDEO.settle, VIDEO.is_private
tell_readme, untell_readme = VIDEO.tell_readme, VIDEO.untell_readme

__all__ = [
    "FOLDER", "OPEN", "OWN", "README", "SLUG", "VIDEO", "drop_empty", "is_private", "is_vault", "root", "settle", "tell_readme", "there",
    "untell_readme", "vaults", "within",
]  # fmt: skip
