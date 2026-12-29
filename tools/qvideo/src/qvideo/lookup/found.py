"""What the sources answered, in `.qvideo/found/`: one file for each artist. So nothing is asked twice, and a rebuilt vault needs
no new look-up."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterator

from qvideo.database import now
from qvideo.files import write_text
from qvideo.lookup.matching import Wanted
from qvideo.vault import Vault

FOLDER = "found"
VERSION = 1  # of what is kept: another is asked anew
LONGEST = 80  # letters of a file's name


def folder(vault: Vault) -> Path:
    return vault.folder / FOLDER


def path(vault: Vault, key: str) -> Path:
    """Named by the key, which has letters and digits only; else what it lost is made up for."""
    name = re.sub(r"[\W_]+", "-", key).strip("-")[:LONGEST]
    if name != key:
        name = f"{name}-{hashlib.sha256(key.encode()).hexdigest()[:8]}".lstrip("-")
    return folder(vault) / f"{name}.json"


def read(file: Path) -> dict[str, Any] | None:
    """None: it is not there, or not to be used."""
    try:
        said = json.loads(file.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return said if isinstance(said, dict) and said.get("version") == VERSION else None


def write(vault: Vault, wanted: Wanted, said: dict[str, Any], before: dict[str, Any], again: bool = False) -> dict[str, Any]:  # fmt: skip
    """Keep what was found. What qvideo wrote into the vault of what was known `before` stays known; when it is asked
    `again`, a file that is not there any more is made again."""
    if "written" in before:
        said.setdefault("written", {**before["written"], **({"again": True} if again else {})})
    head = {"version": VERSION, "name": wanted.name, "key": wanted.key, "asked_at": now(), "asked_as": wanted.number or wanted.entity}  # fmt: skip
    kept = {**head, **said}
    save(vault, kept)
    return kept


def save(vault: Vault, said: dict[str, Any]) -> None:
    write_text(path(vault, said["key"]), json.dumps(said, ensure_ascii=False, indent=1) + "\n")


def all(vault: Vault) -> Iterator[dict[str, Any]]:
    """Everything that was found, or was not."""
    for file in sorted(folder(vault).glob("*.json")):
        if said := read(file):
            yield said
