"""Photos as a domain of the box (Istanbul/Phase1-QfotoIntegration).

`Photos/` in a box is a qfoto Master Folder: ordinary files by year and month, qfoto's library beside
them in `Photos/.qfoto/`, and its gallery at `Photos/index.html` (D1). qfoto does the photo work, and
Caixa uses only what it promises other programs (`qfoto.commands`, and the files described in its guide
"Using qfoto from another program"; D3).

The facts about photos stay in qfoto's database (D2). The box's own holds what is Caixa's: the names
found in photos, the identity each belongs to, and the face chosen for an identity.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from caixa.box import Box

#: The folder in the box, and the library's own inside it.
FOLDER = "Photos"
LIBRARY = ".qfoto"
#: What a box's README says of it.
README = """\
- `Photos/` holds the photos, by year and month, each named for the moment it was taken. Open
  `Photos/index.html` to look through them: by person, place, camera, tag or album, and on a map.
  What is known about them is in `Photos/.qfoto/` (hidden), with a README of its own.
"""
_NEXT = "- `index.html` is where to start:"


def root(box: "Box") -> Path:
    """The Master Folder of the box's photos, whether it is there yet or not."""
    return box.root / FOLDER


def there(box: "Box") -> bool:
    """Whether the box has a photo library."""
    return (root(box) / LIBRARY / "library.yaml").is_file()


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


__all__ = ["FOLDER", "LIBRARY", "README", "root", "tell_readme", "there"]
