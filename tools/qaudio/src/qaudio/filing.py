"""Which songs are one album, whose it is, and where each file goes (Rules, sections 2 and 7)."""

from __future__ import annotations

import os
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Iterable, Iterator, Mapping, Sequence

from qaudio import dates, names, naming
from qaudio.answers import Answers
from qaudio.everyone import Everyone, best
from qaudio.purposes import Purpose
from qaudio.sound import Sound
from qaudio.tags import Credit, Tags

MANY, NOBODY = "*", "?"  # in place of an owner's key: of many artists, and not known whose
VARIOUS = "Various Artists"
DISC_FOLDER = re.compile(r"(?:.*[\s\-_(\[])?(?:disc|disk|cd)[\s\-_]*\d{1,2}[)\]]?", re.IGNORECASE)
FIELD = re.compile(r"\{(\w+)\}")


@dataclass(eq=False)
class Album:
    key: str  # what makes it one album
    title: str
    album_key: str
    owner: str | None = None  # a spelling of their name; None: of many artists, or not known
    many: bool = False
    year: int | None = None
    discs: int = 1
    largest: int = 0  # the largest number of a track
    label: str | None = None
    kind: str | None = None
    musicbrainz_id: str | None = None
    group_id: str | None = None
    folder: str | None = None  # where its files are in the vault
    release_id: int | None = None
    written: tuple[object, ...] | None = None  # what its row in the database says
    places: set[tuple[int, int]] = field(default_factory=set)  # (disc, track) of its songs


@dataclass(eq=False)
class Item:
    """A file, read, that is to have its place."""

    path: Path
    size: int
    modified: int  # nanoseconds
    sound: Sound
    tags: Tags
    ending: str = ""  # with its dot, of what will be in the vault
    folder: str = ""  # which folder it lies in; those of an album's discs count as one
    album: Album | None = None
    place: str = ""  # from the vault
    known: tuple[str, str] | None = (
        None  # the fingerprints of the file and of its sound, once they are
    )

    def __post_init__(self) -> None:
        self.ending = self.ending or self.path.suffix.lower()
        self.folder = self.folder or together(self.path.parent)


def together(folder: Path | PurePosixPath) -> str:
    """A folder by name; one for a disc is the album's."""
    if DISC_FOLDER.fullmatch(folder.name):
        folder = folder.parent
    return unicodedata.normalize("NFC", folder.as_posix())


Judged = Mapping[tuple[str, str], str | None]  # by folder and album: whose it is, or None for many


class Albums:
    """The albums of some files, together with those a vault has."""

    def __init__(
        self, everyone: Everyone, database: sqlite3.Connection | None = None, judged: Judged = {}
    ) -> None:
        self.everyone, self.database, self.judged = everyone, database, judged
        self.by_key: dict[str, Album] = {}
        self.decided: dict[tuple[str, str], str | None] = {}  # as `judged`, for the next time

    def judge(self, items: Sequence[Item]) -> None:
        """Give each song that names an album its album."""
        owned: dict[tuple[str, str], list[Item]] = defaultdict(list)  # by the album and its owner
        loose: dict[tuple[str, str], list[Item]] = defaultdict(list)  # by the folder and the album
        who: dict[tuple[str, str], set[str]] = defaultdict(set)  # the owners named in a folder
        for item in items:
            title = item.tags.values.get("cx_album")
            if not title:
                continue
            album, owners = names.key(title), item.tags.of("album_artist")
            if owners or item.tags.of_many:
                owner = MANY if item.tags.of_many else self.everyone.of(owners[0]).key
                owned[album, owner].append(item)
                who[item.folder, album].add(owner)
            else:
                loose[item.folder, album].append(item)
        for (folder, album), songs in loose.items():
            named = who.get((folder, album), set())
            owned[album, self._owner(folder, album, songs, named)] += songs
        for (album, owner), songs in owned.items():
            for key, part in self._editions(f"{album}|{owner}", songs):
                self._fill(key, album, owner, part)

    def _owner(self, folder: str, album: str, songs: list[Item], named: set[str]) -> str:
        """Whose an album is when its songs do not say."""
        if (folder, album) in self.judged:
            said = self.judged[folder, album]
            owner = MANY if said is None else self.everyone.of(said).key if said else NOBODY
        elif len(named) == 1:
            return next(iter(named))
        else:
            owner = self._most(songs)
        one = None if owner in (MANY, NOBODY) else self.everyone.by_key(owner).shown
        self.decided[folder, album] = "" if owner == NOBODY else one
        return owner

    def _most(self, songs: list[Item]) -> str:
        """The artist of at least half of the songs, and of more than any other."""
        if any(song.tags.values.get("cx_is_compilation") for song in songs):
            return MANY
        found: Counter[str] = Counter()
        for song in songs:
            found.update(
                list(dict.fromkeys(self.everyone.of(one).key for one in song.tags.of("artist")))
            )
        if not found:
            return NOBODY
        (first, times), *rest = found.most_common()  # (of several, the one named first)
        if times == len(songs) or (times * 2 >= len(songs) and (not rest or rest[0][1] < times)):
            return first
        return MANY

    def _editions(self, key: str, songs: list[Item]) -> Iterable[tuple[str, list[Item]]]:
        """Songs that say different numbers of MusicBrainz are different albums when they have the same
        places."""
        here = self.known(key)
        by_number: dict[str, list[Item]] = defaultdict(list)
        for song in songs:
            by_number[song.tags.values.get("musicbrainz_release_id") or ""].append(song)
        numbers = [one for one in by_number if one]
        first = (here.musicbrainz_id if here else None) or (numbers[0] if numbers else "")
        together = by_number.pop("", [])
        there = set(here.places) if here else {_position(song) for song in by_number.get(first, [])}
        for number, part in by_number.items():
            apart = self.known(f"{key}|{number}") is not None
            if number != first and (apart or there & {_position(song) for song in part}):
                yield f"{key}|{number}", part
            else:
                together += part
        if together:
            yield key, together

    def known(self, key: str) -> Album | None:
        """An album the vault has, or one of those just judged."""
        if key in self.by_key or self.database is None:
            return self.by_key.get(key)
        row = self.database.execute(
            "SELECT release_id, cx_album, album_key, name_id, of_many_artists, cx_year, discs, folder, cx_label, cx_release_type,"
            " musicbrainz_release_id, musicbrainz_release_group_id FROM cx_release WHERE release_key = ?", (key,)
        ).fetchone()  # fmt: skip
        if row is None:
            return None
        album = Album(
            key, row[1], row[2], None, bool(row[4]), row[5], row[6], folder=row[7], label=row[8], kind=row[9], musicbrainz_id=row[10],
            group_id=row[11], release_id=row[0],
        )  # fmt: skip
        if row[3] is not None:
            album.owner = self.everyone.by_id[row[3]].shown
        for disc, track, count in self.database.execute(
            "SELECT cx_disc_number, cx_track_number, cx_track_count FROM cx_recording WHERE release_id = ?",
            (row[0],),
        ):
            album.places.add((disc or 1, track or 0))
            album.largest = max(album.largest, track or 0, count or 0)
        self.by_key[key] = album
        return album

    def _fill(self, key: str, album_key: str, owner: str, songs: list[Item]) -> None:
        """What the songs of an album say of it."""
        values = [song.tags.values for song in songs]

        def most(column: str) -> str | None:
            said = Counter(one[column] for one in values if one.get(column))
            return best(said) if said else None

        album = self.known(key)
        if album is None:
            album = self.by_key[key] = Album(key, most("cx_album") or "", album_key)
            album.many = owner == MANY
            if owner not in (MANY, NOBODY):
                album.owner = self.everyone.by_key(owner).shown
        album.label = most("cx_label") or album.label
        album.kind = most("cx_release_type") or album.kind
        album.musicbrainz_id = album.musicbrainz_id or most("musicbrainz_release_id")
        album.group_id = album.group_id or most("musicbrainz_release_group_id")
        if album.year is None:
            album.year = year_of(
                [
                    (
                        one.get("cx_date_first_released"),
                        one.get("cx_date_released"),
                        one.get("cx_date"),
                    )
                    for one in values
                ]
            )
        for song in songs:
            song.album = album
            disc, track = _position(song)
            album.places.add((disc, track))
            album.discs = max(album.discs, disc, song.tags.values.get("cx_disc_count") or 1)
            album.largest = max(album.largest, track, song.tags.values.get("cx_track_count") or 0)


def _position(song: Item) -> tuple[int, int]:
    return song.tags.values.get("cx_disc_number") or 1, song.tags.values.get("cx_track_number") or 0


def year_of(songs: Sequence[tuple[str | None, str | None, str | None]]) -> int | None:
    """An album's year, from when each song first came out, came out, and its date: the one most agree on;
    of several, the latest."""
    said = [first for first, _released, _date in songs if first]
    if len(said) < len(songs):
        said = [released for _first, released, _date in songs if released] or [
            date for *_, date in songs if date
        ]
    years = Counter(int(one[:4]) for one in said)
    return max(years, key=lambda one: (years[one], one)) if years else None


def meet(items: Iterable[Item], everyone: Everyone) -> None:
    """Get to know everyone who is named in these files."""
    for item in items:
        tags = item.tags
        tags.credits = list(_divided(tags.credits, everyone.answers))
        for credit in tags.credits:
            everyone.of(
                credit.name, tags.musicbrainz_ids.get(credit.name), tags.sort_names.get(credit.name)
            )
        everyone.count(credit.name for credit in tags.credits)


def plan(items: Sequence[Item], albums: Albums, filing: Filing | None = None) -> None:
    """Give every file its album; and with `filing` its place. `meet` comes first."""
    albums.judge(items)
    if filing is not None:
        for item in items:
            item.place = filing.place(item)


def _divided(credits: Iterable[Credit], answers: Answers) -> Iterator[Credit]:
    """A name that the owner says stands for several gives way to those."""
    there: set[tuple[str, str, str | None]] = set()
    for credit in credits:
        for name in answers.who(credit.name) or [credit.name]:
            what = credit.role, answers.key(name), credit.detail
            if what not in there:
                there.add(what)
                yield credit._replace(name=name)


# --- where a file goes ----------------------------------------------------------------------------------


class Filing:
    """The places in a vault, by its purpose."""

    def __init__(
        self,
        purpose: Purpose,
        everyone: Everyone,
        root: Path,
        folders: Iterable[tuple[str, str]] = (),
    ) -> None:
        self.purpose, self.everyone, self.root = purpose, everyone, root
        self.there: dict[str, dict[str, str]] = (
            {}
        )  # by a folder: those in it, by their names as compared
        self.waiting = {
            part.casefold()
            for one in purpose.filing
            for part in one.split("/")[:-1]
            if "{" not in part
        }
        self.albums = dict(folders)  # which album has a folder: by the folder in small letters

    def waits(self, path: str) -> bool:
        """Whether a file lies where those go of which too little is known: `Unsorted`, `Undated`."""
        return bool(self.waiting & {part.casefold() for part in path.split("/")[:-1]})

    def place(self, item: Item) -> str:
        """Where a file goes, from the vault. Every file has a place."""
        return self.choose(item)[1]

    def choose(self, item: Item) -> tuple[bool, str]:
        """Its place, and whether anything was known of it."""
        for number, pattern in enumerate(self.purpose.filing, start=1):
            *parents, last = pattern.split("/")
            values = self.values(item, "{various}" in pattern)
            of_album = item.album if any("{album}" in one for one in parents) else None
            made = [_filled(one, values) for one in (*parents, last)]
            if any(not one for one in made):
                continue
            name = naming.file(str(made[-1]), item.ending)
            if of_album is not None and of_album.folder is not None:
                return True, f"{of_album.folder}/{name}"
            folder = ""
            for one in made[:-1]:
                folder = self.known(folder, naming.folder(str(one)))
            if of_album is not None:
                folder = of_album.folder = self._alone(folder, of_album.key)
            return number < len(self.purpose.filing), f"{folder}/{name}" if folder else name
        raise AssertionError("the last place in `filing` takes every file")

    def known(self, parent: str, name: str) -> str:
        """A folder as it is there already, however its name is written; else as it is to be made."""
        here = self.there.get(parent)
        if here is None:
            here = self.there[parent] = {}
            at = self.root / parent
            for one in sorted(os.listdir(at)) if at.is_dir() else []:
                if not one.startswith(".") and (at / one).is_dir():
                    here.setdefault(names.key(one), unicodedata.normalize("NFC", one))
        found = here.setdefault(names.key(name), name)
        return f"{parent}/{found}" if parent else found

    def _alone(self, folder: str, key: str) -> str:
        """An album's own folder: another album may have one of that name."""
        for number in range(1, 1000):
            chosen = folder if number == 1 else f"{folder} {number}"
            if self.albums.setdefault(chosen.casefold(), key) == key:
                return chosen
        raise AssertionError("there is always another number")

    def values(self, item: Item, various: bool = False) -> dict[str, str]:
        """What is known of a file, by the names that `filing` has for it."""
        said, tags, album = item.tags.values, item.tags, item.album
        own = unicodedata.normalize("NFC", item.path.stem)
        found: dict[str, object] = {
            "file": own,
            "title": said.get("cx_title") or untitled(own, tags),
        }
        artists = tags.of("artist")
        if album is not None:
            found |= {
                "album": album.title,
                "year": album.year,
                "various": VARIOUS if album.many else None,
            }
            found["disc"] = said.get("cx_disc_number") if album.discs > 1 else None
            digits = max(2, len(str(album.largest)))
        else:
            digits = 2
        if track := said.get("cx_track_number"):
            found["track"] = f"{track:0{digits}}"
        if various:
            found["artist"] = credited(
                [self.shown(one) for one in artists], [self.shown(one) for one in tags.of("guest")]
            )
        elif album is not None:
            found["artist"] = self.shown(album.owner) if album.owner else None
        elif artists:
            found["artist"] = self.shown(artists[0])
        if shows := tags.of("show"):
            found["show"] = self.shown(shows[0])
            found["year"] = None  # (its own, not that of the album it came in)
        if date := said.get("cx_date"):
            found["date"] = date
            if album is None or shows:
                found["year"] = date[:4]
        return {name: naming.inside(str(value)) for name, value in found.items() if value}

    def shown(self, spelling: str) -> str:
        return self.everyone.of(spelling).shown


def untitled(own: str, tags: Tags) -> str:
    """The title of a file that has none: its name, without the number and the date it begins with."""
    text = own.replace("_", " ").strip()
    if found := dates.find(text):
        text = found.after or found.before or text
    if track := tags.values.get("cx_track_number"):
        text = re.sub(rf"^(?:\d+-)?0*{track}\b[\s.\-–_]*(?=\S)", "", text)
    return text


def credited(artists: Sequence[str], guests: Sequence[str]) -> str:
    """The artists of a song in one line: `Rui Prado & Ana Reis feat. Olle Brandt`."""

    def line(who: Sequence[str]) -> str:
        return " & ".join(filter(None, [", ".join(who[:-1]), who[-1]])) if who else ""

    return line(artists) + (f" feat. {line(guests)}" if guests and artists else "")


def _filled(pattern: str, values: Mapping[str, str]) -> str | None:
    """A line of `filing` with its values; None when one is not known that must be."""
    out, at = "", 0
    while at < len(pattern):
        sign = pattern[at]
        if sign == "[":
            depth, end = 1, at
            while depth:
                end += 1
                depth += {"[": 1, "]": -1}.get(pattern[end], 0)
            out += _filled(pattern[at + 1 : end], values) or ""
            at = end + 1
        elif found := FIELD.match(pattern, at):
            if not values.get(found[1]):
                return None
            out += values[found[1]]
            at = found.end()
        else:
            out += sign
            at += 1
    return out
