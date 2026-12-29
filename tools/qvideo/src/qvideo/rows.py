"""What is known of a video, as rows of the database (Schema, section 5)."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Sequence

from qvideo import metadata, names, tags
from qvideo.everyone import Everyone, One, best
from qvideo.filing import Item, film_bytes
from qvideo.film import Film
from qvideo.known import Known


@dataclass(frozen=True)
class File:
    """A file as it stands in the vault."""

    path: str  # from the vault
    size: int
    modified: int  # nanoseconds
    sha256: str
    film_sha256: str
    beside: Sequence[str] = field(default=())  # paths from the vault


def modified_at(nanoseconds: int) -> str:
    """When a file was last changed, exactly, as the database writes it."""
    seconds, rest = divmod(nanoseconds, 1_000_000_000)
    whole = datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    return f"{whole}.{rest:09}".rstrip("0").rstrip(".") + "Z"


def stamp(root: Path, beside: Sequence[str]) -> str:
    """The sizes and times of the files beside a video: whether one of them has changed since."""
    said = []
    for path in beside:
        try:
            stat = (root / path).stat()
            said.append(f"{stat.st_size} {stat.st_mtime_ns}")
        except OSError:
            said.append("gone")
    return ", ".join(said)


def new_import(database: sqlite3.Connection, how: str, source: str | None, now: str) -> int:
    added = database.execute(
        "INSERT INTO cx_import (import_uuid, started_at, how, source) VALUES (?, ?, ?, ?)", (str(uuid.uuid4()), now, how, source)
    )  # fmt: skip
    assert added.lastrowid is not None
    return added.lastrowid


def _of_the_file(root: Path, file: File, film: Film, now: str) -> dict[str, Any]:
    return {
        "file_path": file.path, "file_name": PurePosixPath(file.path).name,
        "file_type": os.path.splitext(file.path)[1].lower().lstrip("."), "file_size_bytes": file.size,
        "file_modified_at": modified_at(file.modified), "file_sha256": file.sha256, "film_sha256": file.film_sha256,
        "film_bytes": film_bytes(film, file.size), "beside": json.dumps(list(file.beside), ensure_ascii=False),
        "beside_stamp": stamp(root, file.beside), "last_seen_at": now, "missing_since": None,
        "reader_version": metadata.VERSION, "container": film.container, "picture_kind": film.picture, "sound_kind": film.sound,
        "plays": film.plays, "length_seconds": round(film.seconds, 3), "width": film.width, "height": film.height,
        "frame_rate": film.frame_rate, "bit_rate": film.bit_rate,
    }  # fmt: skip


# What a file is known by: with another film, its pictures and its loudness are another's.
OF_THE_FILM = "still_made_at = NULL, still = NULL, strip_pictures = 0, loudness_measured_at = NULL, loudness_lufs = NULL, loudest_peak_dbfs = NULL"  # fmt: skip


class Rows:
    """Writes videos, and everyone and everything they name."""

    def __init__(self, database: sqlite3.Connection, everyone: Everyone, root: Path) -> None:
        self.database, self.everyone, self.root = database, everyone, root
        self.who = tags.followed(database)
        self.said = [
            name for (name,) in database.execute("SELECT name FROM pragma_table_info('cx_video')")
            if name.startswith("cx_") and name != "cx_year"
        ]  # fmt: skip
        self.genres: dict[str, int] = {
            key: one for one, key in database.execute("SELECT genre_id, genre_key FROM cx_genre")
        }
        self.tags: dict[str, int] = {
            key: one for one, key in database.execute("SELECT tag_id, tag_key FROM cx_tag")
        }
        self.genre_spellings: dict[str, Counter[str]] = defaultdict(Counter)
        self.begin()

    def add(
        self, item: Item, file: File, import_id: int | None, now: str, added: str | None = None
    ) -> int:
        """A video that is new; `added`: when it was, if that was before."""
        values = _of_the_file(self.root, file, item.film, now) | {
            "import_id": import_id,
            "added_at": added or now,
            "came_as": item.came_as,
        }
        columns = list(values)
        row = self.database.execute(
            f"INSERT INTO cx_video ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})", [values[one] for one in columns]
        )  # fmt: skip
        assert row.lastrowid is not None
        self.set_known(row.lastrowid, item.known)
        return row.lastrowid

    def replace(self, video_id: int, item: Item, file: File, now: str) -> None:
        """A video whose file is another now: moved, named otherwise, or there again."""
        ask = self.database.execute
        [(film, beside)] = ask(
            "SELECT film_sha256, beside_stamp FROM cx_video WHERE video_id = ?", (video_id,)
        )
        values = _of_the_file(self.root, file, item.film, now)
        if film != file.film_sha256 or beside != values["beside_stamp"]:
            ask(f"UPDATE cx_video SET {OF_THE_FILM} WHERE video_id = ?", (video_id,))
        ask(
            f"UPDATE cx_video SET {', '.join(f'{one} = ?' for one in values)} WHERE video_id = ?",
            (*values.values(), video_id),
        )
        self.set_known(video_id, item.known)

    def set_known(self, video_id: int, known: Known) -> None:
        """Everything that is known of it, in place of what was known before."""
        ask = self.database.execute
        for table in (
            "cx_credit",
            "cx_video_genre",
            "cx_video_tag",
            "cx_value_source",
            "cx_value_conflict",
        ):
            ask(f"DELETE FROM {table} WHERE video_id = ?", (video_id,))
        values = {name: known.values.get(name) for name in self.said} | {"read_error": known.error}
        ask(
            f"UPDATE cx_video SET {', '.join(f'{one} = ?' for one in values)} WHERE video_id = ?",
            (*values.values(), video_id),
        )
        places: Counter[str] = Counter()
        for credit in known.credits:
            places[credit.role] += 1
            name_id = self.name(self.everyone.of(credit.name))
            ask(
                "INSERT INTO cx_credit VALUES (?, ?, ?, ?, ?)",
                (video_id, credit.role, places[credit.role], name_id, credit.name),
            )
            ask(
                "INSERT OR IGNORE INTO cx_spelling (spelling, name_id) VALUES (?, ?)",
                (credit.name, name_id),
            )
        for position, tag in enumerate(known.tags, start=1):
            tag_id = self.tag(tag.name)
            ask(
                "INSERT INTO cx_video_tag VALUES (?, ?, ?, ?, ?, ?)",
                (video_id, position, tag_id, tag.name, tag.said_as, tag.category),
            )
            ask("INSERT OR IGNORE INTO cx_tag_spelling (spelling, tag_id) VALUES (?, ?)", (tag.name, tag_id))  # fmt: skip
        for genre in known.genres:
            ask("INSERT OR IGNORE INTO cx_video_genre VALUES (?, ?)", (video_id, self.genre(genre)))
        self.database.executemany(
            "INSERT INTO cx_value_source VALUES (?, ?, ?)",
            [(video_id, what, source) for what, source in known.sources.items()],
        )
        self.database.executemany(
            "INSERT INTO cx_value_conflict VALUES (?, ?, ?, ?)",
            [(video_id, what, source, said) for (what, source), said in known.conflicts.items()],
        )

    def name(self, one: One) -> int:
        """The number of an artist, who is written down when they are new."""
        if one.name_id is None:
            added = self.database.execute(
                "INSERT INTO cx_name (name, name_key, sort_name, musicbrainz_id, link) VALUES (?, ?, ?, ?, ?)",
                (one.shown, one.key, one.sort_name, one.musicbrainz_id, one.link),
            )
            one.name_id = added.lastrowid
            assert one.name_id is not None
            self.everyone.by_id[one.name_id] = one
            self._back.append(lambda: setattr(one, "name_id", None))
        return one.name_id

    def tag(self, tag: str) -> int:
        return self._one("cx_tag", "tag", self.tags, self.who.key(tag), tag)

    def genre(self, genre: str) -> int:
        key = names.key(genre)
        self.genre_spellings[key][genre] += 1
        return self._one("cx_genre", "genre", self.genres, key, genre)

    def _one(self, table: str, what: str, there: dict[str, int], key: str, shown: str) -> int:
        if key not in there:
            added = self.database.execute(
                f"INSERT INTO {table} ({what}, {what}_key) VALUES (?, ?)", (shown, key)
            )
            assert added.lastrowid is not None
            there[key] = added.lastrowid
            self._back.append(lambda: there.pop(key))
        return there[key]

    def begin(self) -> None:
        """What is written from here on may be taken back."""
        self._back: list[Callable[[], object]] = []

    def undo(self) -> None:
        """What was written since `begin` was taken back: it is not in the database."""
        for undo in reversed(self._back):
            undo()

    def settle(self) -> set[int]:
        """What follows from all videos together: how often each spelling is used and so which is shown, what each tag is; and
        what belongs to no video any more goes. The videos that have other tags now, as somebody said that some are one, or none.
        """
        ask = self.database.execute
        others = self._regroup()
        for spellings, uses, one in (("cx_spelling", "cx_credit", "name_id"), ("cx_tag_spelling", "cx_video_tag", "tag_id")):  # fmt: skip
            ask(f"UPDATE {spellings} SET uses = 0")
            ask(
                f"INSERT INTO {spellings} (spelling, {one}, uses) SELECT spelling, {one}, count(*) FROM {uses} WHERE true GROUP BY spelling"
                f" ON CONFLICT (spelling) DO UPDATE SET uses = excluded.uses, {one} = excluded.{one}"
            )
        ask("DELETE FROM cx_name WHERE name_id NOT IN (SELECT name_id FROM cx_credit)")
        ask("DELETE FROM cx_genre WHERE genre_id NOT IN (SELECT genre_id FROM cx_video_genre)")
        ask("DELETE FROM cx_tag WHERE tag_id NOT IN (SELECT tag_id FROM cx_video_tag)")
        self._names()
        others |= self._tags()
        for key, spellings_of in self.genre_spellings.items():
            ask(
                "UPDATE cx_genre SET genre = ? WHERE genre_key = ? AND genre <> ?",
                (best(spellings_of), key, best(spellings_of)),
            )
        return others

    def _regroup(self) -> set[int]:
        """Each spelling belongs to the tag that it is by now. (Every spelling is there, so no file has to be read for it.)"""
        ask, videos = self.database.execute, set[int]()
        for spelling, tag_id, key in ask("SELECT spelling, tag_id, tag_key FROM cx_tag_spelling JOIN cx_tag USING (tag_id)").fetchall():  # fmt: skip
            if self.who.key(spelling) != key:
                videos.update(one for (one,) in ask("SELECT video_id FROM cx_video_tag WHERE tag_id = ? AND spelling = ?", (tag_id, spelling)))  # fmt: skip
                ask("UPDATE cx_video_tag SET tag_id = ? WHERE tag_id = ? AND spelling = ?", (self.tag(spelling), tag_id, spelling))  # fmt: skip
        return videos

    def _names(self) -> None:
        uses = self._uses("cx_spelling", "name_id")
        there = self.database.execute(
            "SELECT name_id, name, sort_name, musicbrainz_id, link FROM cx_name"
        ).fetchall()
        for name_id, *before in there:
            one = self.everyone.by_id[name_id]
            one.spellings = uses[name_id] or Counter({before[0]: 0})
            after = [one.shown, one.sort_name, one.musicbrainz_id, one.link]
            if after != before:
                self.database.execute(
                    "UPDATE cx_name SET name = ?, sort_name = ?, musicbrainz_id = ?, link = ? WHERE name_id = ?",
                    (*after, name_id),
                )

    def _tags(self) -> set[int]:
        """What the owner says of a tag comes first, then what another program says. Else a tag that a field for people names in one
        video is a person in all of them, and one among keywords a subject. The videos of those that are, or were, no tag at all.
        """
        uses = self._uses("cx_tag_spelling", "tag_id")
        said: dict[int, str] = {}
        for tag_id, as_what in self.database.execute(
            "SELECT DISTINCT tag_id, said_as FROM cx_video_tag WHERE said_as IS NOT NULL"
        ):
            said[tag_id] = min(as_what, said.get(tag_id, as_what))  # ("person" before "subject")
        videos: set[int] = set()
        for tag_id, key, *before in self.database.execute(
            "SELECT tag_id, tag_key, tag, kind, said_by, link FROM cx_tag"
        ).fetchall():
            if one := self.who.of(key):
                after = [one.name, one.kind, one.said_by, one.link]
            else:
                kind = said.get(tag_id)
                shown = best(uses[tag_id] or Counter({before[0]: 0}))
                after = [shown, kind, "file" if kind else None, None]
            if after == before:
                continue
            self.database.execute(
                "UPDATE cx_tag SET tag = ?, kind = ?, said_by = ?, link = ? WHERE tag_id = ?",
                (*after, tag_id),
            )
            if "none" in (after[1], before[1]):
                videos.update(one for (one,) in self.database.execute("SELECT video_id FROM cx_video_tag WHERE tag_id = ?", (tag_id,)))  # fmt: skip
        return videos

    def _uses(self, table: str, one: str) -> dict[int, Counter[str]]:
        uses: dict[int, Counter[str]] = defaultdict(Counter)
        for spelling, number, count in self.database.execute(f"SELECT spelling, {one}, uses FROM {table}"):  # fmt: skip
            uses[number][spelling] = count
        return uses
