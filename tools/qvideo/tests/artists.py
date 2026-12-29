"""Vaults with artists in the database only, for tests of what is looked up about them: no file is made."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from pathlib import Path
from typing import Any

from large_video_vault import Rows, put

from qvideo import names, naming
from qvideo.database import now
from qvideo.vault import Vault


def vault_of(folder: Path, *videos: tuple[str, ...], **settings: Any) -> Vault:
    """A vault for entertainment with these videos: the artist, the title, and a guest."""
    vault = Vault.create(folder, "entertainment", **settings)
    add(vault, *videos)
    return vault


def add(vault: Vault, *videos: tuple[str, ...]) -> None:
    ask, rows, stamp = vault.database.execute, defaultdict(list), now()
    all: Rows = rows
    known = {name: number for number, name in ask("SELECT name_id, name FROM cx_name")}
    [(count,)] = ask("SELECT count(*) FROM cx_video")

    def number(name: str) -> int:
        if name not in known:
            known[name] = len(known) + 1
            all["cx_name"].append((known[name], name, names.key(name), names.sort_name(name)))
            all["cx_spelling"].append((name, known[name], 1))
        return known[name]

    for at, (artist, title, *guests) in enumerate(videos, start=count + 1):
        file = f"[{naming.inside(artist)}] [{naming.inside(title)}] [{1980 + at}].mp4"
        path = f"{naming.folder(artist)}/{file}"
        mark = hashlib.sha256(f"{at} {path}".encode()).hexdigest()
        all["cx_video"].append(
            (at, path, file, "mp4", 1000, stamp, mark, mark, 1000, file, stamp, stamp, 1, "mp4", "h264", "aac",
             "yes", 180.0, 160, 120, stamp, -14.0, -1.0, stamp, None, 0, title, str(1980 + at), None)
        )  # fmt: skip
        for role, some in (("artist", [artist]), ("guest", guests)):
            for position, name in enumerate(some, start=1):
                all["cx_credit"].append((at, role, position, number(name), name))
    put(vault.database, all)
