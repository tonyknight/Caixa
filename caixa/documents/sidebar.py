"""The box's sidebar on the document pages (InterfaceUpdates R5, R7).

Chattr draws the sidebar once, with the index, and keeps it, when Caixa asks, in `.caixa/sidebar.html`
(its links are the index's own: `#family`, and the box's other pages from its folder). A document
page carries the same piece with every link made to land from its own folder, and the PDF entry
marked as the page it is on. A box with no index of Chattr's has no piece, so its pages carry none.
"""

from __future__ import annotations

import os
import re
from pathlib import PurePosixPath
from urllib.parse import quote

from caixa.box import Box

#: Where Chattr keeps the sidebar for Caixa, relative to the box (`caixa.dashboard.overview`).
PIECE = ".caixa/sidebar.html"


def sidebar(box: Box, folder: PurePosixPath, current: str = "Documents/PDF/PDF.html") -> str:
    """The sidebar for a page in `folder` (relative to the box), or "" when the box has none."""
    piece = box.root / PIECE
    if not piece.is_file():
        return ""
    html = piece.read_text(encoding="utf-8")
    up = quote(os.path.relpath(".", str(folder)).replace(os.sep, "/"), safe="/")
    up = "" if up == "." else up + "/"

    def land(found: "re.Match[str]") -> str:
        href = found.group(1)
        if href.startswith(("http:", "https:", "/", "mailto:")):
            return found.group(0)
        if href.startswith("#"):
            return f'href="{up}index.html{href}"'
        return f'href="{up}{href}"'

    html = re.sub(r'href="([^"]*)"', land, html)
    html = html.replace('data-home="index.html"', f'data-home="{up}index.html"')  # (the find box's way to the box's root)
    here = f'class="out" href="{up}{current}"'
    return html.replace(here, f'class="out current" href="{up}{current}"')


__all__ = ["PIECE", "sidebar"]
