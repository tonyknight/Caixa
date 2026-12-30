"""What a box's README says of the parts that come later: the photos, the audio, the videos and the notes.

The README of a new box speaks of all of them. A box made before there was one of them is told of it with the first
import. A README that a person wrote, or changed at that place, is left alone.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from caixa.box import Box

#: The paragraph that stands after those of the folders.
NEXT = "- `index.html` is where to start:"


def tell(box: "Box", folder: str, paragraph: str, before: tuple[str, ...] = ()) -> None:
    """Add the `paragraph` about a folder, if there is none: in front of the first of `before` that is there, and
    else of `NEXT`."""
    file = box.root / "README.md"
    try:
        said = file.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return
    if (
        f"`{folder}/`" in said
        or said.count(NEXT) != 1
        or "This folder is a box made with Caixa" not in said
    ):
        return
    place = next((one for one in before if said.count(one) == 1), NEXT)
    file.write_text(said.replace(place, paragraph + place), encoding="utf-8")


def untell(box: "Box", paragraph: str) -> None:
    """Take that paragraph out again, when what it speaks of is gone."""
    file = box.root / "README.md"
    try:
        said = file.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return
    if paragraph in said:
        file.write_text(said.replace(paragraph, ""), encoding="utf-8")


__all__ = ["NEXT", "tell", "untell"]
