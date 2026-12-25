"""The library file that Apple Music and iTunes export: when songs were added, their plays, stars and playlists (Rules, section 13)."""

from __future__ import annotations

import csv
import hashlib
import os
import plistlib
import re
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote
from xml.parsers.expat import ExpatError

from qaudio import index, listening, m3u, playlists
from qaudio.errors import QaudioError
from qaudio.listening import Listening
from qaudio.log import Log
from qaudio.playlists import CLOSE, Entry, Finder
from qaudio.vault import Vault
from qaudio.words import words

# Signs that XML does not allow. iTunes wrote them where a tag had them.
FORBIDDEN = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]|&#(?:[xX]0*(?:[0-8bBcCeEfF]|1[0-9a-fA-F])|0*(?:[0-8]|1[124-9]|2\d|3[01]));")  # fmt: skip
FILMS = ("Has Video", "Movie", "TV Show", "Music Video")
OWN = ("Master", "Folder", "Distinguished Kind", "Music", "Movies", "TV Shows", "Podcasts", "Audiobooks", "Party Shuffle")  # fmt: skip
SMART = "A smart playlist of Apple Music, with the songs it had when its library was exported."


@dataclass
class Track:
    title: str
    creator: str
    album: str
    length: float | None  # seconds
    place: str  # the path of its file, as that computer had it
    known: Listening

    @property
    def name(self) -> str:
        return " - ".join(filter(None, (self.creator, self.title))) + (f" ({self.album})" if self.album else "")  # fmt: skip


@dataclass
class Result:
    songs: int = 0  # in that library
    found: int = 0  # of them, in the vault
    lost: list[str] = field(default_factory=list)  # the others
    playlists: playlists.Report = field(default_factory=playlists.Report)
    there: int = 0  # playlists that were here already, by their names
    log: Path | None = None


def take(vault: Vault, file: Path) -> Result:
    """Match the songs of a library with those of the vault, and keep what it knows of them."""
    tracks, lists = read(file)
    result, here = Result(songs=len(tracks)), _Here(vault)
    known: dict[int, Listening] = {}
    found: dict[int, int] = {}  # the number of a track -> its recording
    with closing(Log(vault.logs, "history")) as log:
        for number, track in tracks.items():
            one, how = here.find(track)
            if one is None:
                result.lost.append(track.name)
                log.add(source=track.place, action="history", outcome="not here", reason=track.name)
                continue
            found[number] = one
            if one in known:
                known[one].also(track.known)
            else:
                known[one] = track.known
            log.add(source=track.place, action="history", destination=here.songs[one].path, outcome="found", reason=how)  # fmt: skip
        result.log = log.path
    result.found = len(found)
    with index.keeping(vault) as changes:
        result.playlists = playlists.keep(
            vault
        )  # (some may have been put there since the last time)
        changes.recordings |= listening.take(vault, known)
        result.there = _playlists(vault, lists, tracks, found)
        result.playlists += playlists.keep(vault)
    return result


# --- the file ---


def read(file: Path) -> tuple[dict[int, Track], list[dict[str, Any]]]:
    """Its songs by their numbers, and its playlists as they stand there."""
    try:
        said = plistlib.loads(FORBIDDEN.sub(b"", file.read_bytes()), fmt=plistlib.FMT_XML)
        tracks = {int(number): one for number, one in said["Tracks"].items()}
        lists = [one for one in said.get("Playlists", ()) if one.get("Name")]
    except OSError as error:
        raise QaudioError(f"{file}: {error.strerror or error}") from None
    except (ExpatError, ValueError, KeyError, TypeError, AttributeError, plistlib.InvalidFileException):  # fmt: skip
        raise QaudioError(
            f"{file} is no library of Apple Music or iTunes. In Apple Music it is made with File > Library > Export Library."
        ) from None
    songs = {}
    for number, one in tracks.items():
        if any(one.get(kind) for kind in FILMS) or one.get("Track Type") == "URL":
            continue  # a film, or a station
        length = one.get("Total Time")
        stars = one.get("Rating", 0) / 20 if not one.get("Rating Computed") else 0
        songs[number] = Track(
            str(one.get("Name", "")),
            str(one.get("Artist") or one.get("Album Artist") or ""),
            str(one.get("Album", "")),
            length / 1000 if length else None,
            unquote(re.sub(r"(?i)^file://[^/]*", "", str(one.get("Location", "")))),
            Listening(
                _when(one.get("Date Added")),
                one.get("Play Count", 0),
                _when(one.get("Play Date UTC")),
                stars or None,
            ),
        )
    return songs, lists


def _when(said: Any) -> str | None:
    """A time in UTC; nothing for one that cannot be, such as the beginning of a computer's calendar."""
    return f"{said:%Y-%m-%dT%H:%M:%S}Z" if isinstance(said, datetime) and said.year > 1990 else None


# --- the songs ---


@dataclass
class _Song:
    path: str
    title: str  # its words
    album: str
    length: float


class _Here:
    """The songs of the vault, and where their files were before."""

    def __init__(self, vault: Vault) -> None:
        self.finder = Finder(vault)
        self.songs: dict[int, _Song] = {}
        files, paths = {}, {}
        for one, path, sha256, title, album, length in vault.database.execute(
            "SELECT recording_id, file_path, file_sha256, cx_title, cx_album, length_seconds FROM cx_recording LEFT JOIN cx_release USING"
            " (release_id)"
        ):
            name = title or os.path.splitext(os.path.basename(path))[0]
            self.songs[one] = _Song(path, words(name), words(album or ""), length)
            files[sha256] = paths[path] = one
        places = {}
        for source, destination, sha256 in _came(vault):
            if one := paths.get(destination) or files.get(sha256):
                places[Path(source)] = one
        places.update({vault.root / path: one for path, one in paths.items()})
        self.places = m3u.Places(places)

    def find(self, track: Track) -> tuple[int | None, str]:
        """The recording it is, and how that is known."""
        if track.place:
            one = self.places.find(track.place, Path("/"))
            if one and (self._as_long(track, one) or words(track.title) == self.songs[one].title):
                return one, "by the place of its file"
        said = Entry({}, track.title, track.creator, track.album, track.length)
        one = self.finder.find(said, Path("/")) if track.title else None
        if one and (self._as_long(track, one) or words(track.album) == self.songs[one].album):
            return one, "by its title and artist"
        return None, ""

    def _as_long(self, track: Track, one: int) -> bool:
        return track.length is not None and abs(track.length - self.songs[one].length) <= CLOSE


def _came(vault: Vault) -> Iterator[tuple[str, str, str]]:
    """Where each file was before it was imported, as the logs have it, and where it went."""
    for path in sorted(vault.logs.glob("* import*.csv")):
        with path.open(encoding="utf-8", newline="") as file:
            for line in csv.DictReader(file):
                if line["outcome"] in ("transferred", "skipped"):
                    yield line["source"], line["destination"] or "", line["sha256"] or ""


# --- the playlists ---


def _playlists(vault: Vault, lists: list[dict[str, Any]], tracks: dict[int, Track], found: dict[int, int]) -> int:  # fmt: skip
    """Make files of them, each once; how many are here already by their names. What the vault does not have stays on a list, and
    is found once it has it. One of which it has nothing waits for the next time."""
    database, there = vault.database, 0
    seen = {sha256 for (sha256,) in database.execute("SELECT list_sha256 FROM cx_list")}
    before = {words(title) for (title,) in database.execute("SELECT title FROM cx_playlist")}
    kept: dict[str, int] = defaultdict(int)
    for one in lists:
        title = str(one["Name"])
        kept[title] += 1
        mark = one.get("Playlist Persistent ID") or f"{title} {kept[title]}"
        sha256 = hashlib.sha256(f"a playlist of Apple Music: {mark}".encode()).hexdigest()
        numbers = [item.get("Track ID") for item in one.get("Playlist Items", ())]
        numbers = [number for number in numbers if number in tracks]
        own = any(one.get(kind) for kind in OWN) or one.get("Visible") is False
        if own or sha256 in seen or not any(number in found for number in numbers):
            continue
        path = None
        if words(title) in before:
            there += 1
        else:
            entries = [playlists.track(database, found[number]) if number in found else _lost(tracks[number]) for number in numbers]  # fmt: skip
            note = SMART if one.get("Smart Criteria") else str(one.get("Description", ""))
            path = m3u.put(vault, title, entries, note)
        with database:
            database.execute("INSERT INTO cx_list VALUES (?, ?, ?)", (sha256, title, path))
    return there


def _lost(track: Track) -> dict[str, Any]:
    said = {"title": track.title, "creator": track.creator, "album": track.album, "duration": round((track.length or 0) * 1000)}  # fmt: skip
    return {name: value for name, value in said.items() if value}
