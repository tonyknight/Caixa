"""The original fingerprints that only the database knows (Rules, section 6).

The original fingerprint is a photo's lasting name: links and albums go by it. A photo nobody has
changed has it in its bytes, and one that qfoto converted carries it. One that another program edited
does not. Those few are also written to `.qfoto/data/originals.json`, for a rebuild.
"""

from __future__ import annotations

import json
from pathlib import Path

from qfoto.errors import QfotoError
from qfoto.files import write_text
from qfoto.library import Library

FILE = "originals.json"
CHANGED = (
    "SELECT file_path, file_sha256, original_sha256 FROM cx_photo"
    " WHERE original_sha256 != file_sha256 AND converted_from IS NULL ORDER BY file_path"
)


class Originals:
    """What the file says: found by what a photo holds, or else by where it is."""

    def __init__(self, lines: list[list[str]]) -> None:
        self._of_file = {file: original for _, file, original in lines}
        self._of_path = {path: original for path, _, original in lines}

    def of(self, sha256: str, path: str) -> str | None:
        return self._of_file.get(sha256) or self._of_path.get(path)


def _path(library: Library) -> Path:
    return library.database_path.with_name(FILE)


def save(library: Library) -> None:
    lines = [json.dumps(row, ensure_ascii=False) for row in library.database.execute(CHANGED)]
    path = _path(library)
    if lines or path.exists():
        write_text(path, "[\n" + ",\n".join(lines) + "\n]\n")


def load(library: Library) -> Originals:
    """One that cannot be read is an error: a rebuild must not lose it."""
    path = _path(library)
    try:
        return Originals(json.loads(path.read_text("utf-8")))
    except FileNotFoundError:
        return Originals([])
    except (ValueError, TypeError) as error:
        raise QfotoError(
            f"{path} cannot be read ({error}). It says which photo is which after an edit. To go on"
            " without it, move it away."
        ) from error
