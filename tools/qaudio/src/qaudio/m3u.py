"""The lists of other programs (`.m3u`, `.m3u8`), which become playlists (Rules, section 12)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence
from urllib.parse import urlsplit
from urllib.request import url2pathname

from qaudio import naming, playlists
from qaudio.files import write_text
from qaudio.vault import Vault

NUMBER = re.compile(
    r"^\d{1,3}(?:-\d{1,3})?(?:\s*[.)_-]\s*|\s+)(?=\D)"
)  # before a title in a file's name


@dataclass
class Line:
    """One entry of a list."""

    path: str
    title: str = ""
    creator: str = ""
    length: float | None = None


def read(content: bytes) -> tuple[str, list[Line]]:
    """The name a list gives itself, if any, and what is on it. Addresses of the network are left out."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", "replace")
    name, lines, said = "", [], Line("")
    for line in map(str.strip, text.splitlines()):
        if line.upper().startswith("#EXT-X-"):
            return "", []  # the pieces of a stream
        if line.upper().startswith("#PLAYLIST:"):
            name = line.split(":", 1)[1].strip()
        elif found := re.match(r"(?i)#EXTINF:\s*(-?[\d.]+)[^,]*,(.*)", line):
            creator, dash, title = found[2].strip().partition(" - ")
            seconds = float(found[1]) if re.fullmatch(r"\d+(\.\d+)?", found[1]) else 0
            said = Line("", title if dash else creator, creator if dash else "", seconds or None)
        elif line and not line.startswith("#"):
            if line.lower().startswith("file:"):
                line = url2pathname(urlsplit(line).path)
            if not re.match(r"[A-Za-z][\w+.-]+://", line):
                stem = re.split(r"[/\\]", line)[-1].rpartition(".")
                said.path, said.title = line, said.title or NUMBER.sub("", stem[0] or stem[2])
                lines.append(said)
            said = Line("")
    return name, lines


class Places:
    """Which recording a file is, however a list writes where it is."""

    def __init__(self, recordings: Mapping[Path, int]) -> None:
        self.of = {_plain(str(path)): one for path, one in recordings.items()}
        self.named: dict[str, list[list[str]]] = defaultdict(list)
        for path in self.of:
            parts = path.split("/")
            self.named[parts[-1]].append(parts)

    def find(self, said: str, folder: Path) -> int | None:
        for way in dict.fromkeys((said, said.replace("\\", "/"))):
            path = _plain(os.path.normpath(folder / way))
            if path in self.of:
                return self.of[path]
        # The list is of another computer, or was elsewhere: the same file in a folder of the same name.
        parts = _plain(said.replace("\\", "/")).split("/")
        alike = [(_same(parts, one), one) for one in self.named.get(parts[-1], ())]
        most = max((many for many, _one in alike), default=0)
        best = {self.of["/".join(one)] for many, one in alike if many == most}
        return best.pop() if most > 1 and len(best) == 1 else None


def _plain(path: str) -> str:
    return unicodedata.normalize("NFC", path).casefold()


def _same(one: list[str], other: list[str]) -> int:
    """How many parts two paths have in common, from the end."""
    pairs = zip(reversed(one), reversed(other))
    return next((many for many, (a, b) in enumerate(pairs) if a != b), min(len(one), len(other)))


def take(vault: Vault, lists: Sequence[Path], recordings: Mapping[Path, int]) -> list[str]:
    """Make playlists of the lists that were not seen before; the titles of those made. `recordings`: which
    recording each file is, that a list may name."""
    database = vault.database
    seen = {sha256 for (sha256,) in database.execute("SELECT list_sha256 FROM cx_list")}
    there: dict[tuple[int, ...], str] = {}  # the playlists there are, by what is in them
    held: dict[str, list[int]] = defaultdict(list)
    for path, one in database.execute(
        "SELECT file_path, recording_id FROM cx_playlist JOIN cx_playlist_entry USING (playlist_id) ORDER BY playlist_id, position"
    ):
        held[path].append(one)
    for path, ones in held.items():
        there.setdefault(tuple(ones), path)
    made: list[str] = []
    places = Places(recordings) if lists else None
    for file in lists:
        try:
            content = file.read_bytes()
        except OSError:
            continue
        sha256 = hashlib.sha256(content).hexdigest()
        if sha256 in seen:
            continue
        seen.add(sha256)
        name, lines = read(content)
        assert places is not None
        found = [places.find(line.path, file.parent) for line in lines]
        path = None
        if any(found) and not _of_the_folder(vault, file, lines, found):
            path = there.get(tuple(one or 0 for one in found))
            if path is None:
                title = name or file.stem
                path = put(vault, title, [_track(vault, line, one) for line, one in zip(lines, found)])  # fmt: skip
                there[tuple(one or 0 for one in found)] = path
                made.append(title)
        with database:
            database.execute("INSERT INTO cx_list VALUES (?, ?, ?)", (sha256, str(file), path))
    return made


def seen(vault: Vault, lists: Sequence[Path]) -> None:
    """Note them as taken: when the database is made again, what they became is there, or was removed."""
    with vault.database:
        for file in lists:
            vault.database.execute(
                "INSERT OR IGNORE INTO cx_list VALUES (?, ?, NULL)",
                (hashlib.sha256(file.read_bytes()).hexdigest(), str(file)),
            )


def _of_the_folder(
    vault: Vault, file: Path, lines: Sequence[Line], found: Sequence[int | None]
) -> bool:
    """Whether a list only names what lies beside it: an album, not a choice of songs."""
    for line in lines:
        path = os.path.normpath(file.parent / line.path.replace("\\", "/"))
        if not Path(path).is_relative_to(file.parent):
            return False
    there = [one for one in found if one]
    [(most,)] = vault.database.execute(
        "SELECT coalesce(max(many), 0) FROM (SELECT count(*) AS many FROM cx_recording WHERE release_id IS NOT NULL AND recording_id IN"
        " (SELECT value FROM json_each(?)) GROUP BY release_id)",
        (json.dumps(there),),
    )
    return bool(most * 2 > len(set(there)))


def _track(vault: Vault, line: Line, recording_id: int | None) -> dict[str, Any]:
    if recording_id is None:
        length = {"duration": round(line.length * 1000)} if line.length else {}
        return {"title": line.title, **({"creator": line.creator} if line.creator else {}), **length}  # fmt: skip
    return playlists.track(vault.database, recording_id)


def put(vault: Vault, title: str, tracks: list[dict[str, Any]], note: str = "") -> str:
    """Write a new playlist, under a name that is free."""
    name = naming.file(naming.inside(title), ".json")
    path = next(
        path for one in naming.choices(name) if not (path := vault.playlists / one).exists()
    )
    head = {"title": title, **({"annotation": note} if note else {})}
    write_text(path, playlists.text({"playlist": {**head, "track": tracks}}))
    return path.relative_to(vault.root).as_posix()
