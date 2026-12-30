"""Obsidian vaults in the box: folders of Markdown files, with links between them (Istanbul/Obsidian).

Caixa takes in the Markdown files of a vault, and nothing else, and never changes one. When the vault is a Git
repository, the box follows it. What is written how is in the project's Rules.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from caixa.box import Box

#: The folder of the vaults in the box, and the service of a note's item.
FOLDER = "Obsidian"
#: What a box's README says of it.
README = """\
- `Obsidian/` holds the notes of Obsidian vaults: `Obsidian/<Vault>/`, with every note in its folder and as it was
  written. Open `Obsidian/index.html` to read them link by link, and to search them. Go on writing in the vault, not
  here: importing it again brings the box up to date.
"""


def there(box: "Box") -> bool:
    """Whether the box has notes to read."""
    return (box.root / FOLDER / "index.html").is_file()


__all__ = ["FOLDER", "README", "there"]
