"""What the sources answered, in `.qaudio/found/`: one file for each artist, show or album. So nothing is
asked twice, and a rebuilt vault needs no new look-up (D27)."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterator

from qaudio.database import now
from qaudio.files import write_text
from qaudio.lookup.matching import Wanted
from qaudio.vault import Vault

FOLDER = "found"
VERSION = 1  # of what is kept: another is asked anew
LONGEST = 80  # letters of a file's name


def folder(vault: Vault) -> Path:
    return vault.folder / FOLDER


def path(vault: Vault, kind: str, key: str) -> Path:
    """Named by the key, which has letters and digits only; else what it lost is made up for."""
    name = re.sub(r"[\W_]+", "-", key).strip("-")[:LONGEST]
    if name != key:
        name = f"{name}-{hashlib.sha256(key.encode()).hexdigest()[:8]}".lstrip("-")
    return folder(vault) / f"{kind}s" / f"{name}.json"


def read(file: Path) -> dict[str, Any] | None:
    """None: it is not there, or not to be used."""
    try:
        said = json.loads(file.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return said if isinstance(said, dict) and said.get("version") == VERSION else None


def write(vault: Vault, wanted: Wanted, said: dict[str, Any]) -> dict[str, Any]:
    kept = {
        "version": VERSION,
        "kind": wanted.kind,
        "name": wanted.name,
        "key": wanted.key,
        "asked_at": now(),
        "asked_as": wanted.number or wanted.entity,
        "albums": {one.key: {"title": one.title} for one in wanted.albums},
        **said,
    }
    text = json.dumps(kept, ensure_ascii=False, indent=1)
    write_text(path(vault, wanted.kind, wanted.key), text + "\n")
    return kept


def all(vault: Vault) -> Iterator[dict[str, Any]]:
    """Everything that was found, or was not."""
    for file in sorted(folder(vault).glob("*/*.json")):
        if said := read(file):
            yield said
