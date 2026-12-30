"""The page of the notes when Caixa serves the box (Istanbul/Obsidian, D2, D38).

The box's own pages may run no script but those they carry themselves. This one has its scripts, its data and its fonts as files, all
in `Obsidian/.reader/`: it gets a policy that lets in those, and Caixa's answers, and nothing else."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from caixa.box import Box

FOLDER, READER = "Obsidian", ".reader"
#: Where the page asks for earlier versions.
ASKED = "api/caixa/rpc"


@dataclass(frozen=True)
class Page:
    body: bytes
    policy: str


def policy(server: str) -> str:
    """For a server at `http://127.0.0.1:1234/`. Styles may stand in the page: diagrams have theirs inside."""
    own = f"{server}box/{FOLDER}/{READER}/"
    return (
        f"default-src 'none'; script-src {own}; style-src {own} 'unsafe-inline'; font-src {own}; img-src data:; "
        f"connect-src {server}{ASKED}; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"
    )


def page(box: Box, file: Path, server: str) -> Optional[Page]:
    """The page as it is to be sent when `file` is that; `None` for any other file."""
    root = (box.root / FOLDER).resolve()
    if file != root / "index.html" or not (root / READER).is_dir():
        return None
    return Page(file.read_bytes(), policy(server))
