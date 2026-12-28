"""What a file says of itself, as rows of the database (Schema, section 5)."""

from __future__ import annotations

import os
import sqlite3
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any, Callable

from qaudio import names
from qaudio.everyone import Everyone, One, best
from qaudio.filing import Album, Item, together, year_of
from qaudio.sound import READERS, Sound
from qaudio.tags import Tags

OF_THE_ALBUM = {
    "cx_album",
    "cx_label",
    "cx_release_type",
    "musicbrainz_release_id",
    "musicbrainz_release_group_id",
}


@dataclass(frozen=True)
class File:
    """A file as it stands in the vault, and what it was made from."""

    path: str  # from the vault
    size: int
    modified: int  # nanoseconds
    sha256: str
    sound_sha256: str
    converted_from: str | None = None  # a kind of sound
    source_sound_sha256: str | None = None


def modified_at(nanoseconds: int) -> str:
    """When a file was last changed, exactly, as the database writes it."""
    seconds, rest = divmod(nanoseconds, 1_000_000_000)
    whole = datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    return f"{whole}.{rest:09}".rstrip("0").rstrip(".") + "Z"


def new_import(database: sqlite3.Connection, how: str, source: str | None, now: str) -> int:
    added = database.execute(
        "INSERT INTO cx_import (import_uuid, started_at, how, source) VALUES (?, ?, ?, ?)", (str(uuid.uuid4()), now, how, source)
    )  # fmt: skip
    assert added.lastrowid is not None
    return added.lastrowid


def _of_the_file(file: File, sound: Sound, now: str, reader: int) -> dict[str, Any]:
    return {
        "file_path": file.path, "file_name": PurePosixPath(file.path).name,
        "file_type": os.path.splitext(file.path)[1].lower().lstrip("."), "file_size_bytes": file.size,
        "file_modified_at": modified_at(file.modified), "file_sha256": file.sha256, "sound_sha256": file.sound_sha256,
        "sound_bytes": sum(size for _start, size in sound.parts), "source_sound_sha256": file.source_sound_sha256,
        "converted_from": file.converted_from, "last_seen_at": now, "missing_since": None, "reader_version": reader,
        "read_error": None, "plays_as_it_is": int(sound.plays_where_it_lies), "sound_kind": sound.kind, "length_seconds": round(sound.seconds, 3), "bit_rate": sound.bit_rate,
        "sample_rate": sound.sample_rate, "bit_depth": sound.bit_depth, "channels": sound.channels,
    }  # fmt: skip


class Rows:
    """Writes recordings, everyone on them, and their albums."""

    def __init__(
        self, database: sqlite3.Connection, everyone: Everyone, centre: str = "artist"
    ) -> None:
        self.database, self.everyone, self.reader = database, everyone, READERS.get(centre, 1)
        self.tagged = [
            name for (name,) in database.execute("SELECT name FROM pragma_table_info('cx_recording')")
            if name.startswith("cx_") and name != "cx_year"
        ]  # fmt: skip
        self.genres: dict[str, int] = {
            key: one for one, key in database.execute("SELECT genre_id, genre_key FROM cx_genre")
        }
        self.genre_spellings: dict[str, Counter[str]] = defaultdict(Counter)
        self.begin()

    def add(
        self, item: Item, file: File, import_id: int | None, now: str, added: str | None = None
    ) -> int:
        """A recording that is new; `added`: when it was, if that was before."""
        values = _of_the_file(file, item.sound, now, self.reader) | {
            "import_id": import_id,
            "added_at": added or now,
        }
        columns = list(values)
        row = self.database.execute(
            f"INSERT INTO cx_recording ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})", [values[one] for one in columns]
        )  # fmt: skip
        assert row.lastrowid is not None
        self.set_tags(row.lastrowid, item)
        return row.lastrowid

    def replace(self, recording_id: int, item: Item, file: File, now: str) -> None:
        """A recording whose file is another now: moved, tagged, or there again."""
        values = _of_the_file(file, item.sound, now, self.reader)
        ask = self.database.execute
        [(heard, release)] = ask(
            "SELECT sound_sha256, release_id FROM cx_recording WHERE recording_id = ?",
            (recording_id,),
        )
        if heard == file.sound_sha256 and file.source_sound_sha256 is None:
            del (
                values["source_sound_sha256"],
                values["converted_from"],
            )  # it is still made from that
        if heard != file.sound_sha256:  # it is to be heard again, and its album with it
            ask(
                "UPDATE cx_recording SET loudness_measured_at = NULL WHERE recording_id = ?",
                (recording_id,),
            )
            ask(
                "UPDATE cx_release SET loudness_measured_at = NULL WHERE release_id = ?", (release,)
            )
        ask(
            f"UPDATE cx_recording SET {', '.join(f'{one} = ?' for one in values)} WHERE recording_id = ?", (*values.values(), recording_id)
        )  # fmt: skip
        self.set_tags(recording_id, item)

    def set_tags(self, recording_id: int, item: Item) -> None:
        """Everything the tags say, in place of what they said before."""
        ask, tags = self.database.execute, item.tags
        for table in (
            "cx_credit",
            "cx_recording_genre",
            "cx_lyrics",
            "cx_value_source",
            "cx_value_conflict",
        ):
            ask(f"DELETE FROM {table} WHERE recording_id = ?", (recording_id,))
        shows = tags.of("show")
        [(before,)] = ask(
            "SELECT release_id FROM cx_recording WHERE recording_id = ?", (recording_id,)
        )
        values = {name: tags.values.get(name) for name in self.tagged} | {
            "release_id": self.release(item.album) if item.album else None,
            "show_id": self.name(self.everyone.of(shows[0])) if shows else None,
            "cover_in_file": tags.picture,
        }
        ask(
            f"UPDATE cx_recording SET {', '.join(f'{one} = ?' for one in values)} WHERE recording_id = ?",
            (*values.values(), recording_id),
        )
        if values["release_id"] != before:  # both albums have other songs now, and may be louder
            ask(
                "UPDATE cx_release SET loudness_measured_at = NULL WHERE release_id IN (?, ?)",
                (before, values["release_id"]),
            )
        places: Counter[str] = Counter()
        for role, name, detail in tags.credits:
            places[role] += 1
            name_id = self.name(self.everyone.of(name))
            ask(
                "INSERT INTO cx_credit VALUES (?, ?, ?, ?, ?, ?)",
                (recording_id, role, places[role], name_id, name, detail),
            )
            ask(
                "INSERT OR IGNORE INTO cx_spelling (spelling, name_id) VALUES (?, ?)",
                (name, name_id),
            )
        for genre in tags.genres:
            ask(
                "INSERT OR IGNORE INTO cx_recording_genre VALUES (?, ?)",
                (recording_id, self.genre(genre)),
            )
        if tags.lyrics:
            ask("INSERT INTO cx_lyrics VALUES (?, ?)", (recording_id, tags.lyrics))
        self.database.executemany(
            "INSERT INTO cx_value_source VALUES (?, ?, ?)",
            [(recording_id, what, tag) for what, tag in tags.sources.items()],
        )
        self.database.executemany(
            "INSERT INTO cx_value_conflict VALUES (?, ?, ?, ?)",
            [(recording_id, what, tag, said) for (what, tag), said in tags.conflicts.items()],
        )

    def name(self, one: One) -> int:
        """The number of someone, who is written down when they are new."""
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

    def genre(self, genre: str) -> int:
        key = names.key(genre)
        self.genre_spellings[key][genre] += 1
        if key not in self.genres:
            added = self.database.execute(
                "INSERT INTO cx_genre (genre, genre_key) VALUES (?, ?)", (genre, key)
            )
            assert added.lastrowid is not None
            self.genres[key] = added.lastrowid
            self._back.append(lambda: self.genres.pop(key))
        return self.genres[key]

    def release(self, album: Album) -> int:
        """The number of an album, whose row says what is known of it by now."""
        values = {
            "cx_album": album.title, "album_key": album.album_key, "name_id": self.name(self.everyone.of(album.owner)) if album.owner else None,
            "of_many_artists": int(album.many), "release_key": album.key, "cx_year": album.year, "cx_label": album.label,
            "cx_release_type": album.kind, "discs": album.discs, "folder": album.folder, "musicbrainz_release_id": album.musicbrainz_id,
            "musicbrainz_release_group_id": album.group_id,
        }  # fmt: skip
        said = tuple(values.values())
        if album.written != said:
            before = album.release_id, album.written
            self._back.append(lambda: _again(album, *before))
            if album.release_id is None:
                added = self.database.execute(
                    f"INSERT INTO cx_release ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
                    said,
                )
                album.release_id = added.lastrowid
            else:
                self.database.execute(
                    f"UPDATE cx_release SET {', '.join(f'{one} = ?' for one in values)} WHERE release_id = ?",
                    (*said, album.release_id),
                )
            album.written = said
        assert album.release_id is not None
        return album.release_id

    def begin(self) -> None:
        """What is written from here on may be taken back."""
        self._back: list[Callable[[], object]] = []

    def undo(self) -> None:
        """What was written since `begin` was taken back: it is not in the database."""
        for undo in reversed(self._back):
            undo()

    def settle(self) -> None:
        """What follows from all recordings together: how often each spelling is used and so which is shown,
        each album's year and discs; and what belongs to no recording any more goes."""
        ask = self.database.execute
        ask(
            "DELETE FROM cx_release WHERE release_id NOT IN (SELECT release_id FROM cx_recording WHERE release_id IS NOT NULL)"
        )
        ask("UPDATE cx_spelling SET uses = 0")
        ask(
            "INSERT INTO cx_spelling (spelling, name_id, uses) SELECT spelling, name_id, count(*) FROM cx_credit WHERE true GROUP BY spelling"
            " ON CONFLICT (spelling) DO UPDATE SET uses = excluded.uses, name_id = excluded.name_id"
        )
        ask(
            "DELETE FROM cx_name WHERE name_id NOT IN (SELECT name_id FROM cx_credit) AND name_id NOT IN"
            " (SELECT name_id FROM cx_release WHERE name_id IS NOT NULL)"
        )
        ask("DELETE FROM cx_genre WHERE genre_id NOT IN (SELECT genre_id FROM cx_recording_genre)")
        self._names()
        self._releases()
        self._folders()
        for key, spellings in self.genre_spellings.items():
            ask(
                "UPDATE cx_genre SET genre = ? WHERE genre_key = ? AND genre <> ?",
                (best(spellings), key, best(spellings)),
            )

    def _names(self) -> None:
        uses: dict[int, Counter[str]] = defaultdict(Counter)
        for spelling, name_id, count in self.database.execute(
            "SELECT spelling, name_id, uses FROM cx_spelling"
        ):
            uses[name_id][spelling] = count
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

    def _folders(self) -> None:
        """An album whose folder is not known, or no longer the one of its songs, has the one that all of
        them lie in, when nothing else does."""
        lie: dict[int, set[str]] = defaultdict(set)
        hold: dict[str, set[int | None]] = defaultdict(set)
        for path, release in self.database.execute(
            "SELECT file_path, release_id FROM cx_recording WHERE missing_since IS NULL"
        ):
            folder = together(PurePosixPath(path).parent)
            hold[folder].add(release)
            if release is not None:
                lie[release].add(folder)
        for release, before in self.database.execute(
            "SELECT release_id, folder FROM cx_release"
        ).fetchall():
            folders = lie[release]
            if not folders or before in folders:
                continue
            only = next(iter(folders))
            after = only if len(folders) == 1 and len(hold[only]) == 1 and only != "." else None
            if after != before:
                self.database.execute(
                    "UPDATE cx_release SET folder = ? WHERE release_id = ?", (after, release)
                )

    def _releases(self) -> None:
        songs: dict[int, list[tuple[str | None, str | None, str | None]]] = defaultdict(list)
        discs: Counter[int] = Counter()
        for release_id, first, released, date, disc, count in self.database.execute(
            "SELECT release_id, cx_date_first_released, cx_date_released, cx_date, cx_disc_number, cx_disc_count FROM cx_recording"
            " WHERE release_id IS NOT NULL ORDER BY recording_id"
        ):
            songs[release_id].append((first, released, date))
            discs[release_id] = max(discs[release_id], disc or 1, count or 1)
        for release_id, *before in self.database.execute(
            "SELECT release_id, cx_year, discs FROM cx_release"
        ).fetchall():
            after = [year_of(songs[release_id]), discs[release_id]]
            if after != before:
                self.database.execute(
                    "UPDATE cx_release SET cx_year = ?, discs = ? WHERE release_id = ?",
                    (*after, release_id),
                )


def _again(album: Album, release_id: int | None, written: tuple[object, ...] | None) -> None:
    album.release_id, album.written = release_id, written


def tags_of(tags: Tags) -> int:
    """How much the tags of a file say."""
    return len(tags.values) + len(tags.credits) + len(tags.genres) + bool(tags.lyrics)
