"""When each video came in, with which import, and where it was before: in `.qvideo/imports.jsonl`, since no file says it itself. A line for each
import and for each video, and for each import that was taken back; none is ever changed.
"""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from qvideo.database import now

FILE = "imports.jsonl"


@dataclass
class Arrivals:
    imports: dict[str, dict[str, Any]] = field(default_factory=dict)  # by their number
    films: dict[str, dict[str, Any]] = field(default_factory=dict)  # by their fingerprint


def read(folder: Path) -> Arrivals:
    """What is written. A line that was cut off by a power cut is passed by."""
    found = Arrivals()
    try:
        lines = (folder / FILE).read_text("utf-8", "replace").splitlines()
    except FileNotFoundError:
        return found
    for line in lines:
        try:
            said = json.loads(line)
            if "taken_back" in said:
                found.imports.pop(said["import"], None)
                found.films = {
                    film: one
                    for film, one in found.films.items()
                    if one.get("import") != said["import"]
                }
            elif "film" in said:
                found.films[said["film"]] = said
            else:
                found.imports[said["import"]] = said
        except (ValueError, KeyError, TypeError):
            continue
    return found


def keep(database: sqlite3.Connection, folder: Path) -> None:
    """Add what the database knows and the file does not say yet."""
    known = read(folder)
    lines: list[dict[str, Any]] = [
        {"import": number, "how": how, "source": source, "started": started, "finished": finished}
        for number, how, source, started, finished in database.execute(
            "SELECT import_uuid, how, source, started_at, finished_at FROM cx_import WHERE EXISTS (SELECT 1 FROM cx_video v WHERE"
            " v.import_id = cx_import.import_id) ORDER BY import_id"
        )
        if number not in known.imports
    ]
    for film, added, number, came_as in database.execute(
        "SELECT film_sha256, added_at, import_uuid, came_as FROM cx_video LEFT JOIN cx_import USING (import_id) ORDER BY video_id"
    ):
        if film not in known.films:
            lines.append({"film": film, "added": added, "import": number, "came_as": came_as})
    _add(folder, lines)


def taken_back(folder: Path, number: str) -> None:
    """Nothing of this import is here any more."""
    _add(folder, [{"import": number, "taken_back": now()}])


def _add(folder: Path, lines: list[dict[str, Any]]) -> None:
    if not lines:
        return
    path = folder / FILE
    text = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
    with open(path, "ab+") as file:
        if file.tell():
            file.seek(-1, os.SEEK_END)
            if file.read(1) != b"\n":
                text = "\n" + text
        file.write(text.encode())
        file.flush()
        os.fsync(file.fileno())
