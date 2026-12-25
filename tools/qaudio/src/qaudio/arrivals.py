"""When each recording came in, with which import, what it was converted from, and the number of an episode that only its first
file name had: in `.qaudio/imports.jsonl`, since no file says it itself. A line for each import and for each recording, and for each import that was taken back; none is ever changed.
"""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from qaudio.database import now
from qaudio.tags import FILE_NAME

FILE = "imports.jsonl"


@dataclass
class Arrivals:
    imports: dict[str, dict[str, Any]] = field(default_factory=dict)  # by their number
    sounds: dict[str, dict[str, Any]] = field(default_factory=dict)  # by their fingerprint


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
                found.sounds = {
                    heard: one
                    for heard, one in found.sounds.items()
                    if one.get("import") != said["import"]
                }
            elif "sound" in said:
                found.sounds[said["sound"]] = said
            else:
                found.imports[said["import"]] = said
        except (ValueError, KeyError, TypeError):
            continue
    return found


def keep(database: sqlite3.Connection, folder: Path) -> None:
    """Add what the database knows and the file does not say yet."""
    known = read(folder)
    lines: list[dict[str, Any]] = []
    for number, how, source, started, finished in database.execute(
        "SELECT import_uuid, how, source, started_at, finished_at FROM cx_import WHERE EXISTS (SELECT 1 FROM cx_recording r WHERE"
        " r.import_id = cx_import.import_id) ORDER BY import_id"
    ):
        if number not in known.imports:
            lines.append(
                {
                    "import": number,
                    "how": how,
                    "source": source,
                    "started": started,
                    "finished": finished,
                }
            )
    numbers = by_name(database)
    for heard, added, number, was, was_heard in database.execute(
        "SELECT sound_sha256, added_at, import_uuid, converted_from, source_sound_sha256 FROM cx_recording LEFT JOIN cx_import"
        " USING (import_id) ORDER BY recording_id"
    ):
        if heard not in known.sounds:
            line = {
                "sound": heard,
                "added": added,
                "import": number,
                "was": was,
                "was_sound": was_heard,
                "number": numbers.get(heard),
            }
            lines.append({name: value for name, value in line.items() if value is not None})
    _add(folder, lines)


def by_name(database: sqlite3.Connection) -> dict[str, int]:
    """The numbers of episodes that only a file's name says. Filed by its date, its name does not have it any more."""
    return dict(database.execute(
        "SELECT sound_sha256, cx_track_number FROM cx_recording JOIN cx_value_source USING (recording_id)"
        " WHERE field = 'cx_track_number' AND source_tag = ? AND show_id IS NOT NULL", (FILE_NAME,)))  # fmt: skip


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
