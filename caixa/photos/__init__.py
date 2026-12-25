"""Photos as a domain of the box (Istanbul/Phase1-QfotoIntegration).

`Photos/` in a box is a qfoto Master Folder: ordinary files by year and month, qfoto's library beside
them in `Photos/.qfoto/`, and its gallery at `Photos/index.html` (D1). qfoto does the photo work, and
Caixa uses only what it promises other programs (`qfoto.commands`, and the files described in its guide
"Using qfoto from another program"; D3).

The facts about photos stay in qfoto's database (D2). The box's own holds what is Caixa's: the names
found in photos, the identity each belongs to, and the face chosen for an identity.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Optional, Sequence, TypeVar

from caixa import requirements

if TYPE_CHECKING:
    from qfoto.commands import Page

    from caixa.box import Box

#: The folder in the box, and the library's own inside it.
FOLDER = "Photos"
LIBRARY = ".qfoto"
#: What the gallery needs of it; the rest is private.
OPEN = ("gallery", "thumbs", "faces", "map-cache")
#: Where the gallery, served by Caixa, asks for albums to be changed (below the box's address).
CHANGES = f"{FOLDER}/{LIBRARY}/changes"
#: What a box's README says of it.
README = """\
- `Photos/` holds the photos, by year and month, each named for the moment it was taken. Open
  `Photos/index.html` to look through them: by person, place, camera, tag or album, and on a map.
  What is known about them is in `Photos/.qfoto/` (hidden), with a README of its own.
"""
#: How long a job waits for a library that something else has (seconds).
PATIENCE = 10.0
_T = TypeVar("_T")
_NEXT = "- `index.html` is where to start:"


def root(box: "Box") -> Path:
    """The Master Folder of the box's photos, whether it is there yet or not."""
    return box.root / FOLDER


def there(box: "Box") -> bool:
    """Whether the box has a photo library."""
    return is_library(root(box))


def is_library(folder: Path) -> bool:
    """Whether a folder is a qfoto library: this box's or any other."""
    return (folder / LIBRARY / "library.yaml").is_file()


def empty(box: "Box") -> bool:
    """Whether `Photos/` has nothing of a person's in it yet (a library that was being brought in, and
    was stopped, is not theirs: it goes on)."""
    place = root(box)
    if not place.is_dir() or (place / LIBRARY / "copied.json").is_file():
        return True
    return not any(one.name != ".DS_Store" for one in place.iterdir())


def is_private(parts: Sequence[str]) -> bool:
    """Whether a path in the box, as its parts, is of the library and nobody's to see: its database,
    its settings and its logs."""
    said = [part.casefold() for part in parts[:3]]  # (some disks do not tell capitals apart)
    if said[:2] != [FOLDER.casefold(), LIBRARY]:
        return False
    return len(said) == 3 and said[2] not in OPEN


def when_free(work: Callable[..., _T], *of: Any, **how: Any) -> _T:
    """Do a job's work with the library. qfoto lets one at a time change it, and says so to the next: what
    has it is mostly done in a moment (a rename, a change to an album), so a job tries again for a while."""
    from qfoto.commands import Busy

    until = time.monotonic() + PATIENCE
    while True:
        try:
            return work(*of, **how)
        except Busy:
            if time.monotonic() > until:
                raise
            time.sleep(0.1)


def page(box: "Box", file: Path, address: str, changes: Optional[str]) -> Optional["Page"]:
    """The gallery's page as it is to be sent when `file` is that page and the box is served at
    `address`; None for any other file (D18)."""
    if file.parent != root(box).resolve() or file.suffix != ".html" or requirements.missing(["qfoto"]):
        return None
    from qfoto import commands

    said = commands.gallery_page(root(box), f"{address}{FOLDER}/", changes)
    return said if said is not None and said.file == file.name else None


def tell_readme(box: "Box") -> None:
    """Add the paragraph about photos to the README of a box made before there were any. One that a
    person wrote, or changed there, is left alone."""
    file = box.root / "README.md"
    try:
        said = file.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return
    if f"`{FOLDER}/`" not in said and said.count(_NEXT) == 1 and "This folder is a box made with Caixa" in said:
        file.write_text(said.replace(_NEXT, README + _NEXT), encoding="utf-8")


def untell_readme(box: "Box") -> None:
    """Take that paragraph out again, when the photos it speaks of are gone."""
    file = box.root / "README.md"
    try:
        said = file.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return
    if README in said:
        file.write_text(said.replace(README, ""), encoding="utf-8")


# --- undo (D6): qfoto keeps what its library knows, and puts it back ---


def keep(box: "Box", folder: Path) -> None:
    """Before an import of photos: keep what the library knows, in `folder`."""
    if requirements.missing(["qfoto"]):
        return  # (the import says so, and stops there)
    from qfoto import commands

    when_free(commands.keep, root(box), folder)
    if (box.root / "README.md").is_file():
        shutil.copy2(box.root / "README.md", folder / "README.md")


def came_in(box: "Box", folder: Path) -> int:
    """After it, however it ended: note which photos it brought."""
    if not folder.is_dir():
        return 0
    from qfoto import commands

    return when_free(commands.came_in, root(box), folder)


def put_back(
    box: "Box", folder: Path, progress: Optional[Callable[[int, int, str], None]] = None
) -> int:
    """The photos as they were before it. Says how many were taken out."""
    if not folder.is_dir():
        return 0
    from qfoto import commands

    from caixa import settings

    workers = int(settings.load(box)["workers"])
    removed = when_free(commands.put_back, root(box), folder, workers=workers, progress=progress)
    readme = folder / "README.md"  # (one that spoke of photos before the import still does)
    if not there(box) and not (readme.is_file() and README in readme.read_text(encoding="utf-8")):
        untell_readme(box)
    return removed


__all__ = [
    "CHANGES", "FOLDER", "LIBRARY", "OPEN", "README", "came_in", "empty", "is_library", "is_private",
    "keep", "page", "put_back", "root", "tell_readme", "there",
    "untell_readme", "when_free",
]  # fmt: skip
