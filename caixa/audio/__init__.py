"""Music and spoken word as a domain of the box (Istanbul/Phase1-QaudioIntegration).

`Audio/` in a box is a qaudio library: a folder with vaults in it, each called by its folder's name and with a type of
its own (`Audio/Music/`, `Audio/Old Time Radio/`), and one player above them, `Audio/index.html` (D1, D2). qaudio does
the audio work, and Caixa uses only what it promises other programs (`qaudio.commands`, and the files described in its
guide "Using qaudio from another program"; D5).

The facts about artists, albums and songs stay in each vault's own database (D4), and nobody in them becomes an identity
of the box (D3).
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Sequence

from caixa import readme

if TYPE_CHECKING:
    from caixa.box import Box

#: The folder in the box, and qaudio's own: in each vault, and beside the vaults.
FOLDER = "Audio"
OWN = ".qaudio"
#: What the box's pages call it, for its colour.
SLUG = "audio"
#: What the player needs of a vault's, and of the one beside them; the rest is private.
OPEN = ("page", "covers", "playable")
OPEN_ABOVE = ("page", "library.js")
#: What a box's README says of it.
README = """\
- `Audio/` holds music and spoken word, in vaults: `Audio/Music/`, say, with an artist, an album and a song in each
  other, or a show and its episodes. Open `Audio/index.html` to search all of it and to play it. What is known about it
  is in each vault's `.qaudio/` (hidden), with a README of its own.
"""


def root(box: "Box") -> Path:
    """The folder of the box's vaults, whether it is there yet or not."""
    return box.root / FOLDER


def is_vault(folder: Path) -> bool:
    """Whether a folder is a qaudio vault: one of this box or any other."""
    return (folder / OWN / "vault.yaml").is_file()


def vaults(box: "Box") -> list[Path]:
    """The box's vaults, by name."""
    return within(root(box))


def within(folder: Path) -> list[Path]:
    """The vaults directly inside a folder, by name."""
    try:
        found = [one for one in folder.iterdir() if not one.name.startswith(".") and is_vault(one)]
    except OSError:
        return []
    return sorted(found, key=lambda one: (one.name.casefold(), one.name))


def there(box: "Box") -> bool:
    """Whether the box has any audio."""
    return bool(vaults(box))


def drop_empty(folder: Path) -> bool:
    """Take away a vault in which there is nothing: one that was made for files of which none came."""
    from qaudio import commands

    if commands.about(folder).recordings:
        return False
    page = commands.page(folder)
    if [
        one
        for one in folder.iterdir()
        if one.name != OWN and one != page and one.name != ".DS_Store"
    ]:
        return False
    shutil.rmtree(folder)
    return True


def settle(box: "Box", came: Sequence[Path] = ()) -> None:
    """The page above the vaults, which is there from the first one on (D1), and the README's paragraph. With the last
    vault the page goes, and so does the folder when nothing else is in it. The vaults that `came` lead back to the box.
    """
    from qaudio import commands

    from caixa.audio.pages import lead_back

    folder = root(box)
    if not folder.is_dir():
        return
    lead_back(box, came)
    commands.page_above(folder)
    if there(box):
        tell_readme(box)
    elif all(one.name == ".DS_Store" for one in folder.iterdir()):
        shutil.rmtree(folder)


def is_private(parts: Sequence[str]) -> bool:
    """Whether a path in the box, as its parts, is qaudio's own and nobody's to see: a vault's database, its settings
    and its logs."""
    said = [part.casefold() for part in parts[:4]]  # (some disks do not tell capitals apart)
    if said[:1] != [FOLDER.casefold()]:
        return False
    if said[1:2] == [OWN]:
        return len(said) > 2 and said[2] not in OPEN_ABOVE
    return said[2:3] == [OWN] and len(said) > 3 and said[3] not in OPEN


def tell_readme(box: "Box") -> None:
    """Add the paragraph about audio to the README of a box made before there was any."""
    readme.tell(box, FOLDER, README)


def untell_readme(box: "Box") -> None:
    readme.untell(box, README)


__all__ = [
    "FOLDER", "OPEN", "OPEN_ABOVE", "OWN", "README", "SLUG", "drop_empty", "is_private", "is_vault", "root", "settle", "tell_readme", "there",
    "untell_readme", "vaults", "within",
]  # fmt: skip
