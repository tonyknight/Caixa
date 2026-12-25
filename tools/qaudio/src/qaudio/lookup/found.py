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


def write(
    vault: Vault, wanted: Wanted, said: dict[str, Any], before: dict[str, Any], again: bool = False
) -> dict[str, Any]:
    """Keep what was found. What qaudio wrote into the vault of what was known `before` stays known; when it is asked
    `again`, a file that is not there any more is made again."""
    if "written" in before:
        said.setdefault("written", _of(before, again))
    for key, one in said.get("albums", {}).items():
        if "written" in (there := before.get("albums", {}).get(key, {})):
            one.setdefault("written", _of(there, again))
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
    save(vault, kept)
    return kept


def _of(before: dict[str, Any], again: bool) -> dict[str, Any]:
    return {**before["written"], "again": True} if again else dict(before["written"])


def save(vault: Vault, said: dict[str, Any]) -> None:
    text = json.dumps(said, ensure_ascii=False, indent=1)
    write_text(path(vault, said["kind"], said["key"]), text + "\n")


def all(vault: Vault) -> Iterator[dict[str, Any]]:
    """Everything that was found, or was not."""
    for file in sorted(folder(vault).glob("*/*.json")):
        if said := read(file):
            yield said
