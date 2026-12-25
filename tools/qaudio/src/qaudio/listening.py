"""What the owner did with the recordings: added, played, stars, and where to go on (`cx_listening`, `cx_play`).

It is kept by the sound's fingerprint, so it outlives a file's name, its tags and the database: `.qaudio/listening.json` has the same
as `cx_listening`, and `.qaudio/plays/<year>.jsonl` a line for each play.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from qaudio.files import write_text
from qaudio.vault import Vault

FILE = "listening.json"
PLAYS = "plays"
# In the file -> in the table
NAMES = {
    "added": "added_at", "plays": "plays", "last_played": "last_played_at", "stars": "stars", "stars_given": "stars_given_at",
    "place": "place_seconds", "left": "place_at", "heard": "heard_at",
}  # fmt: skip


@dataclass
class Listening:
    """What another program knows of a recording."""

    added: str | None = None  # UTC
    plays: int = 0
    last_played: str | None = None
    stars: float | None = None

    def also(self, other: Listening) -> None:
        """The same recording once more in the same library: its plays come together."""
        self.added = min(filter(None, (self.added, other.added)), default=None)
        self.plays += other.plays
        self.last_played = max(filter(None, (self.last_played, other.last_played)), default=None)
        self.stars = max(filter(None, (self.stars, other.stars)), default=None)


def take(vault: Vault, told: Mapping[int, Listening]) -> set[int]:
    """Keep what another program knows of these recordings; which of them it changed. The same can be told again, or a newer state
    of it: nothing is counted twice. Stars that were given here stay."""
    changed = set()
    with vault.database as database:
        for one, said in told.items():
            sound = "(SELECT sound_sha256 FROM cx_recording WHERE recording_id = ?)"
            database.execute(
                f"INSERT OR IGNORE INTO cx_listening (sound_sha256) VALUES ({sound})", (one,)
            )
            values = "added_at, plays, last_played_at, stars"
            before = database.execute(f"SELECT {values} FROM cx_listening WHERE sound_sha256 = {sound}", (one,)).fetchone()  # fmt: skip
            [after] = database.execute(
                "UPDATE cx_listening SET added_at = min(coalesce(added_at, :added), coalesce(:added, added_at)), plays = max(plays, :plays),"
                " last_played_at = max(coalesce(last_played_at, :last), coalesce(:last, last_played_at)),"
                " stars = CASE WHEN stars_given_at IS NULL THEN coalesce(:stars, stars) ELSE stars END"
                f" WHERE sound_sha256 = {sound.replace('?', ':one')} RETURNING {values}",
                {"added": said.added, "plays": said.plays, "last": said.last_played, "stars": said.stars, "one": one},
            ).fetchall()  # fmt: skip
            if after != before:
                changed.add(one)
        database.execute(f"DELETE FROM cx_listening WHERE {_nothing()}")
    keep(vault)
    return changed


def _nothing() -> str:
    return " AND ".join(f"{one} = 0" if one == "plays" else f"{one} IS NULL" for one in NAMES.values())  # fmt: skip


def keep(vault: Vault) -> None:
    """Write the file, a line for each recording."""
    lines = []
    for sound, *said in vault.database.execute(
        f"SELECT sound_sha256, {', '.join(NAMES.values())} FROM cx_listening ORDER BY sound_sha256"
    ):
        known = {name: _plain(value) for name, value in zip(NAMES, said) if value}
        lines.append(f"{json.dumps(sound)}: {json.dumps(known)}")
    path = vault.folder / FILE
    if lines or path.exists():
        write_text(path, '{"recordings": {\n' + ",\n".join(lines) + "\n}}\n")


def _plain(value: Any) -> Any:
    return int(value) if isinstance(value, float) and value.is_integer() else value


def restore(vault: Vault) -> None:
    """Fill the tables from the files, when the database is made again. A line that was cut off by a power cut is passed by."""
    try:
        said = json.loads((vault.folder / FILE).read_text("utf-8"))["recordings"]
        rows = [(sound, *(one.get(name, 0 if name == "plays" else None) for name in NAMES)) for sound, one in said.items()]  # fmt: skip
    except (OSError, ValueError, KeyError, AttributeError):
        rows = []
    with vault.database as database:
        for row in rows:
            _put(database, f"cx_listening (sound_sha256, {', '.join(NAMES.values())})", row)
        for path in sorted((vault.folder / PLAYS).glob("*.jsonl")):
            for line in path.read_text("utf-8", "replace").splitlines():
                try:
                    play = json.loads(line)
                    _put(database, "cx_play (sound_sha256, played_at)", (play["sound"], play["played"]))  # fmt: skip
                except (ValueError, KeyError, TypeError):
                    continue


def _put(database: sqlite3.Connection, into: str, row: tuple[Any, ...]) -> None:
    try:
        database.execute(f"INSERT OR IGNORE INTO {into} VALUES ({', '.join('?' * len(row))})", row)
    except sqlite3.Error:
        pass  # (a value that somebody wrote by hand, and that cannot be)
