"""Chattr's lists in a box (InterfaceUpdates R13): what Chattr's data mode writes for the shell to
draw from (`chattr.pages.render_pages(data=…)`, ticket 20261130-08): its people and groups (counts
by source, span, each year's entries and pieces) and its mail conversations.

They live in `.caixa/work/chattr/lists.json`; `load` gives `{}` when there are none yet.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

#: The loader Chattr's data pieces call (`caixa.shell.data`, `shell.js`).
CALLBACK = "Caixa.piece"


def path(box: Any) -> Path:
    return Path(box.caixa_dir) / "work" / "chattr" / "lists.json"


def load(box: Any) -> dict[str, Any]:
    try:
        found = json.loads(path(box).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def data_option(box: Any) -> dict[str, str]:
    """What Caixa gives Chattr to turn its data mode on (ticket 19)."""
    return {"callback": CALLBACK, "lists": str(path(box))}


__all__ = ["CALLBACK", "data_option", "load", "path"]
