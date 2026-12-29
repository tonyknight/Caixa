"""What the owner did with the videos: added, played, stars, and where to go on (`cx_listening`, `cx_play`).

It is kept by the film's fingerprint, so it outlives a file's name, its tags and the database: `.qvideo/listening.json` has the same
as `cx_listening`, and `.qvideo/plays/<year>.jsonl` a line for each play.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping

from qvideo.files import write_text
from qvideo.vault import Vault

FILE = "listening.json"
PLAYS = "plays"
# In the file -> in the table
NAMES = {
    "added": "added_at", "plays": "plays", "last_played": "last_played_at", "stars": "stars", "stars_given": "stars_given_at",
    "place": "place_seconds", "left": "place_at",
}  # fmt: skip


@dataclass
class Listening:
    """What another program knows of a video."""

    added: str | None = None  # UTC
    plays: int = 0
    last_played: str | None = None
    stars: float | None = None

    def also(self, other: Listening) -> None:
        """The same video once more in the same library: its plays come together."""
        self.added = min(filter(None, (self.added, other.added)), default=None)
        self.plays += other.plays
        self.last_played = max(filter(None, (self.last_played, other.last_played)), default=None)
        self.stars = max(filter(None, (self.stars, other.stars)), default=None)


def take(vault: Vault, told: Mapping[int, Listening]) -> set[int]:
    """Keep what another program knows of these videos; which of them it changed. The same can be told again, or a newer state
    of it: nothing is counted twice. Stars that were given here stay."""
    changed = set()
    with vault.database as database:
        for one, said in told.items():
            film = "(SELECT film_sha256 FROM cx_video WHERE video_id = ?)"
            database.execute(
                f"INSERT OR IGNORE INTO cx_listening (film_sha256) VALUES ({film})", (one,)
            )
            values = "added_at, plays, last_played_at, stars"
            before = database.execute(f"SELECT {values} FROM cx_listening WHERE film_sha256 = {film}", (one,)).fetchone()  # fmt: skip
            [after] = database.execute(
                "UPDATE cx_listening SET added_at = min(coalesce(added_at, :added), coalesce(:added, added_at)), plays = max(plays, :plays),"
                " last_played_at = max(coalesce(last_played_at, :last), coalesce(:last, last_played_at)),"
                " stars = CASE WHEN stars_given_at IS NULL THEN coalesce(:stars, stars) ELSE stars END"
                f" WHERE film_sha256 = {film.replace('?', ':one')} RETURNING {values}",
                {"added": said.added, "plays": said.plays, "last": said.last_played, "stars": said.stars, "one": one},
            ).fetchall()  # fmt: skip
            if after != before:
                changed.add(one)
        database.execute(f"DELETE FROM cx_listening WHERE {_nothing()}")
    keep(vault)
    return changed


# --- in the served page ------------------------------------------------------------------------------


def _those(vault: Vault, marks: Iterable[str]) -> Iterator[tuple[str, int, str]]:
    """The videos that these marks, the beginnings of fingerprints, name: the mark, the number and the fingerprint."""
    for mark in marks:
        for one, film in vault.database.execute(
            "SELECT video_id, film_sha256 FROM cx_video WHERE film_sha256 BETWEEN ? AND ?",
            (mark, mark + "g"),
        ):
            yield mark, one, film


def played(vault: Vault, plays: Iterable[tuple[str, str]]) -> set[int]:
    """Write down that videos were played, and when. The same play told twice is one."""
    changed = set()
    for mark, when in plays:
        for _, one, film in _those(vault, (mark,)):
            with vault.database as database:
                new = database.execute("INSERT OR IGNORE INTO cx_play (film_sha256, played_at) VALUES (?, ?)", (film, when)).rowcount  # fmt: skip
                if new:
                    _append(vault.folder / PLAYS / f"{when[:4]}.jsonl", {"film": film, "played": when})  # fmt: skip
                    changed.add(one)
    return changed


def _append(path: Path, said: dict[str, str]) -> None:
    """One more line. One before it that was cut off by a power cut stays a line of its own."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as file:
        begun = file.seek(0, 2)
        if begun:
            file.seek(-1, 2)
            begun = file.read(1) != b"\n"
        file.write(b"\n" * bool(begun) + json.dumps(said).encode() + b"\n")


def give(vault: Vault, stars: Mapping[str, tuple[str, float]]) -> set[int]:
    """Give stars, 0 for none; `stars`: when, and how many. What was given last counts."""
    changed = set()
    with vault.database as database:
        for mark, one, film in _those(vault, stars):
            when, many = stars[mark]
            database.execute("INSERT OR IGNORE INTO cx_listening (film_sha256) VALUES (?)", (film,))  # fmt: skip
            if database.execute(
                "UPDATE cx_listening SET stars = ?, stars_given_at = ? WHERE film_sha256 = ? AND coalesce(stars_given_at, '') < ?",
                (many, when, film, when),
            ).rowcount:
                changed.add(one)
    if changed:
        keep(vault)
    return changed


def left(vault: Vault, places: Mapping[str, tuple[str, float]]) -> set[int]:
    """Keep where videos go on; `places`: when that was, and the second, 0 when it came to its end. What was said last counts."""
    changed = set()
    with vault.database as database:
        for mark, one, film in _those(vault, places):
            when, place = places[mark]
            row = (place or None, when)
            database.execute("INSERT OR IGNORE INTO cx_listening (film_sha256) VALUES (?)", (film,))  # fmt: skip
            if database.execute(
                "UPDATE cx_listening SET place_seconds = ?, place_at = ? WHERE film_sha256 = ? AND coalesce(place_at, '') < ?"
                " AND place_seconds IS NOT ?",
                (*row, film, when, row[0]),
            ).rowcount:
                changed.add(one)
        database.execute(f"DELETE FROM cx_listening WHERE {_nothing()}")
    if changed:
        keep(vault)
    return changed


# --- its files ---------------------------------------------------------------------------------------


def counted(vault: Vault) -> dict[str, tuple[int, str | None, float | None]]:
    """How often each film was played, when last, and its stars: as the page shows them."""
    return {film: (plays, last, stars) for film, plays, last, stars in vault.database.execute(
        "SELECT r.film_sha256, coalesce(l.plays, 0) + coalesce(p.many, 0), nullif(max(coalesce(l.last_played_at, ''), coalesce(p.last, '')), ''),"
        " coalesce(l.stars, r.cx_stars) FROM cx_video r LEFT JOIN cx_listening l USING (film_sha256) LEFT JOIN"
        " (SELECT film_sha256, count(*) AS many, max(played_at) AS last FROM cx_play GROUP BY film_sha256) p USING (film_sha256)")}  # fmt: skip


def _nothing() -> str:
    return " AND ".join(f"{one} = 0" if one == "plays" else f"{one} IS NULL" for one in NAMES.values())  # fmt: skip


def keep(vault: Vault) -> None:
    """Write the file, a line for each video."""
    lines = []
    for film, *said in vault.database.execute(
        f"SELECT film_sha256, {', '.join(NAMES.values())} FROM cx_listening ORDER BY film_sha256"
    ):
        known = {name: _plain(value) for name, value in zip(NAMES, said) if value or (name == "stars" and value is not None)}  # fmt: skip
        lines.append(f"{json.dumps(film)}: {json.dumps(known)}")
    path = vault.folder / FILE
    if lines or path.exists():
        write_text(path, '{"videos": {\n' + ",\n".join(lines) + "\n}}\n")


def _plain(value: Any) -> Any:
    return int(value) if isinstance(value, float) and value.is_integer() else value


def restore(vault: Vault) -> None:
    """Fill the tables from the files, when the database is made again. A line that was cut off by a power cut is passed by."""
    try:
        said = json.loads((vault.folder / FILE).read_text("utf-8"))["videos"]
        rows = [(film, *(one.get(name, 0 if name == "plays" else None) for name in NAMES)) for film, one in said.items()]  # fmt: skip
    except (OSError, ValueError, KeyError, AttributeError):
        rows = []
    with vault.database as database:
        for row in rows:
            _put(database, f"cx_listening (film_sha256, {', '.join(NAMES.values())})", row)
        for path in sorted((vault.folder / PLAYS).glob("*.jsonl")):
            for line in path.read_text("utf-8", "replace").splitlines():
                try:
                    play = json.loads(line)
                    _put(database, "cx_play (film_sha256, played_at)", (play["film"], play["played"]))  # fmt: skip
                except (ValueError, KeyError, TypeError):
                    continue


def _put(database: sqlite3.Connection, into: str, row: tuple[Any, ...]) -> None:
    try:
        database.execute(f"INSERT OR IGNORE INTO {into} VALUES ({', '.join('?' * len(row))})", row)
    except sqlite3.Error:
        pass  # (a value that somebody wrote by hand, and that cannot be)
