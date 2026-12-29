"""Playlists: JSPF files in `Playlists/` (Rules, section 13).

A person can write one by hand, or have one written: titles and artists are enough, or the names of the files. An entry is
found by the fingerprint in its `identifier`, else by its `location`, else by what it is called. One that was found without a
fingerprint gets it written into the file, so that a renamed or a moved file cannot lose it. What is not in the vault stays in
the file, and is found once it is there.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Iterator, NamedTuple
from urllib.parse import quote, unquote, urlsplit
from urllib.request import url2pathname

from qvideo import answers, called, names, naming
from qvideo.errors import QvideoError
from qvideo.files import write_text
from qvideo.vault import Vault
from qvideo.words import words

APP = "https://github.com/tonyknight/qvideo"  # whose part of `extension` is qvideo's
FILM = "qvideo:"  # what a fingerprint in an `identifier` begins with
ENDINGS = (".json", ".jspf")
AND = re.compile(r"\s*(?:[,&;/+]|\b(?:and|with|x)\b)\s*", re.IGNORECASE)
CLOSE = 5  # seconds two lengths of the same video may differ
# What people write behind a title, and does not make it another video.
NO_MATTER = frozenset(
    """official original music lyric lyrics video videoclip clip visualizer visualiser audio version hd hq uhd sd 4k 480p 576p 720p 1080p
    1440p 2160p remaster remastered restored upscaled stereo mono the in""".split()
)


@dataclass
class Entry:
    """One line of a playlist, as the file has it."""

    said: dict[str, Any]
    title: str = ""
    creator: str = ""
    length: float | None = None  # seconds
    location: str = ""
    film: str = ""  # its fingerprint, or the start of it
    video_id: int | None = None

    @classmethod
    def of(cls, said: Any) -> Entry:
        if not isinstance(said, dict):
            raise QvideoError(f"{json.dumps(said, ensure_ascii=False)[:60]} is no track")
        length = said.get("duration")
        marks = [one[len(FILM) :].lower() for one in _several(said, "identifier") if one.startswith(FILM)]  # fmt: skip
        return cls(
            said,
            _text(said, "title"),
            _text(said, "creator"),
            length / 1000 if isinstance(length, (int, float)) and length > 0 else None,
            next(iter(_several(said, "location")), ""),
            next((one for one in marks if re.fullmatch(r"[0-9a-f]{16,64}", one)), ""),
        )

    def know(self, film: str) -> None:
        """Write the fingerprint into it."""
        others = [one for one in _several(self.said, "identifier") if not one.startswith(FILM)]
        mark, self.film = FILM + film, film
        self.said["identifier"] = [*others, mark] if others else mark


@dataclass
class Playlist:
    said: dict[str, Any]  # the whole file
    title: str
    creator: str = ""
    note: str = ""
    query: str = ""  # of one that keeps itself up to date
    sort: str = ""
    entries: list[Entry] = field(default_factory=list)


@dataclass
class Report:
    """What became of the playlists."""

    changed: list[str] = field(
        default_factory=list
    )  # the titles of those that are new or different
    gone: list[str] = field(default_factory=list)
    lost: int = 0  # entries of the changed ones that are not in the vault
    failed: list[tuple[str, str]] = field(default_factory=list)  # files, and why

    def __bool__(self) -> bool:
        return bool(self.changed or self.gone)


# --- the files ---------------------------------------------------------------------------------------


def _several(said: dict[str, Any], name: str) -> list[str]:
    """JSPF has some of its values in lists; people write one."""
    value = said.get(name)
    return [one for one in (value if isinstance(value, list) else [value]) if isinstance(one, str) and one]  # fmt: skip


def _text(said: dict[str, Any], name: str) -> str:
    value = said.get(name)
    return " ".join(str(value).split()) if isinstance(value, (str, int, float)) else ""


def read(content: bytes, name: str = "") -> Playlist:
    """What a file says; `name` is the title of one that has none."""
    try:
        said = json.loads(content.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise QvideoError("it is not in UTF-8") from None
    except ValueError as error:
        raise QvideoError(f"it is no JSON: {error}") from None
    if isinstance(said, dict) and "playlist" not in said and "track" in said:
        said = {"playlist": said}
    if not isinstance(said, dict) or not isinstance(inner := said.get("playlist"), dict):
        raise QvideoError('it is no playlist: it does not begin with {"playlist": {')
    ours = inner.get("extension")
    ours = ours.get(APP) if isinstance(ours, dict) else None
    ours = ours[0] if isinstance(ours, list) and ours else ours
    ours = ours if isinstance(ours, dict) else inner
    query, tracks = _text(ours, "query"), inner.get("track")
    if tracks is None and not query:
        raise QvideoError('it has no list of videos: "track": [')
    if not isinstance(tracks, list) and tracks is not None:
        raise QvideoError('"track" is no list')
    return Playlist(
        said, _text(inner, "title") or name, _text(inner, "creator"), _text(inner, "annotation"), query, _text(ours, "sort"),
        [Entry.of(track) for track in tracks or ()] if not query else [],
    )  # fmt: skip


def text(said: dict[str, Any]) -> str:
    """A playlist's file: a line for each video, so that a person can read and change it."""

    def one(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False)

    lines = []
    for name, value in said["playlist"].items():
        if name == "track" and value:
            tracks = ",\n".join(f"    {one(track)}" for track in value)
            lines.append(f'  "track": [\n{tracks}\n  ]')
        else:
            lines.append(f"  {one(name)}: {one(value)}")
    rest = "".join(f", {one(name)}: {one(value)}" for name, value in said.items() if name != "playlist")  # fmt: skip
    return '{"playlist": {\n' + ",\n".join(lines) + "\n}" + rest + "}\n"


def free(vault: Vault, title: str, folder: Path | None = None, ending: str = ".json") -> Path:
    """Where a new playlist with this title is to be: under a name that nothing has."""
    folder = folder or vault.playlists
    name = naming.folder(title) + ending
    return next(path for one in naming.choices(name) if not (path := folder / one).exists())


def location(path: str) -> str:
    """Where a video is, seen from `Playlists/`."""
    return "../" + quote(path, safe="/!$&'()*+,;=:@")


def track(database: sqlite3.Connection, video_id: int) -> dict[str, Any]:
    """A video as an entry of a playlist."""
    [(title, name, length, path, film)] = database.execute(
        "SELECT cx_title, file_name, length_seconds, file_path, film_sha256 FROM cx_video WHERE video_id = ?", (video_id,)
    )  # fmt: skip
    people = database.execute(
        "SELECT name FROM cx_credit JOIN cx_name USING (name_id) WHERE video_id = ? AND role = 'artist' ORDER BY position",
        (video_id,),
    )
    creator = ", ".join(one for (one,) in people)
    return {
        "title": title or os.path.splitext(name)[0], **({"creator": creator} if creator else {}),
        "duration": round(length * 1000), "location": location(path), "identifier": FILM + film,
    }  # fmt: skip


# --- finding -----------------------------------------------------------------------------------------


class _Video(NamedTuple):
    video_id: int
    more: frozenset[str]  # the words of what else its name says: `Live`, and its year
    length: float
    noted: bool
    date: str


class Finder:
    """Finds what an entry means."""

    def __init__(self, vault: Vault) -> None:
        self.vault, self.database = vault, vault.database
        self._titles: dict[str, list[_Video]] | None = None
        self._answers: answers.Answers | None = None

    def find(self, entry: Entry, folder: Path) -> int | None:
        """The video, if it is in the vault; `folder`: where the playlist is."""
        return (
            (self.by_mark(entry.film) if entry.film else None)
            or (self._by_location(entry.location, folder) if entry.location else None)
            or (self._by_words(entry) if entry.title else None)
        )

    def film(self, video_id: int) -> str:
        [(film,)] = self.database.execute("SELECT film_sha256 FROM cx_video WHERE video_id = ?", (video_id,))  # fmt: skip
        return str(film)

    def by_mark(self, film: str) -> int | None:
        for (one,) in self.database.execute(
            "SELECT video_id FROM cx_video WHERE film_sha256 BETWEEN ? AND ? ORDER BY missing_since IS NOT NULL LIMIT 1",
            (film, film + "g"),
        ):
            return int(one)
        return None

    def by_path(self, path: str) -> int | None:
        for form in dict.fromkeys((path, unicodedata.normalize("NFC", path))):
            for (one,) in self.database.execute(
                "SELECT video_id FROM cx_video WHERE file_path = ? AND missing_since IS NULL",
                (form,),
            ):
                return int(one)
        return None

    def _by_location(self, said: str, folder: Path) -> int | None:
        """A path or an address of a file, seen from the playlist or from the vault."""
        if re.match(r"(?i)file:", said):
            places = [Path(url2pathname(urlsplit(said).path))]
        elif re.match(r"[A-Za-z][\w+.-]+:", said):
            return None
        else:
            ways = dict.fromkeys((unquote(said), said))
            places = [at / way for way in ways for at in (folder, self.vault.root)]
        for place in places:
            path = Path(os.path.normpath(place))
            if path.is_relative_to(self.vault.root):
                found = self.by_path(path.relative_to(self.vault.root).as_posix())
                if found:
                    return found
        return None

    def _by_words(self, entry: Entry) -> int | None:
        """By title and artist, or by the name of its file; without an artist only if there is no doubt."""
        for title, said, creator in _ways(entry):
            videos = [one for one in self._called(title) if all(word in one.more or word.isdigit() for word in said)]  # fmt: skip
            if creator:
                videos = [one for one in videos if self._made(one, creator)]
            if videos and (creator or len(videos) == 1):
                return min(
                    videos,
                    key=lambda one: (
                        len(said - one.more),  # (another year)
                        entry.length is not None and abs(one.length - entry.length) > CLOSE,
                        one.noted and not said,
                        one.date or "9",
                        one.video_id,
                    ),
                ).video_id
        return None

    def _called(self, title: str) -> list[_Video]:
        """Those with this title, or whose file has this name."""
        if self._titles is None:
            self._titles = defaultdict(list)
            for number, title_of, name, note, length, date in self.database.execute(
                "SELECT video_id, cx_title, file_name, cx_note, length_seconds, coalesce(cx_date, '') FROM cx_video WHERE missing_since IS NULL"
            ):
                stem = os.path.splitext(name)[0]
                more = frozenset(words(f"{note or ''} {date[:4]}").split())
                video = _Video(number, more, length, bool(note), date)
                for way in {_plain(one) for one in (title_of, stem, name) if one}:
                    self._titles[way].append(video)
        return self._titles.get(title, [])

    def _made(self, video: _Video, creator: str) -> bool:
        """Whether they made it, or are among those who did."""
        asked = self._keys(creator)
        return any(
            key in asked or not asked.isdisjoint(self._keys(name))
            for name, key in self.database.execute(
                "SELECT name, name_key FROM cx_credit JOIN cx_name USING (name_id) WHERE video_id = ?", (video.video_id,)
            )
        )  # fmt: skip

    def _keys(self, name: str) -> set[str]:
        """They, and each of them."""
        if self._answers is None:
            self._answers = answers.read(self.vault.folder / answers.FILE)
        bare, others = names.guests(name)
        return {self._answers.key(one) for one in (name, bare, *others, *AND.split(bare)) if one}


def _ways(entry: Entry) -> Iterator[tuple[str, frozenset[str], str]]:
    """How it may be meant: the words of its title, those of what stands behind it and makes it another video, such as `Live`
    or a year, and the artist. Someone may have written the artist into the title too."""
    yield _plain(entry.title), frozenset(), entry.creator
    both = [] if entry.creator else [called.entertainment(entry.title)]
    for said in (called.entertainment(f"x - {entry.title}"), *both):
        if said.title and said.artist:
            more = words(" ".join([*said.notes, (said.date or "")[:4]])).split()
            by = entry.creator or (said.artist if said in both else "")
            yield _plain(said.title), frozenset(more) - NO_MATTER, by


def _plain(title: str) -> str:
    return words(title) or title.strip()


# --- keeping -----------------------------------------------------------------------------------------


def files_in(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(
        path
        for path in folder.rglob("*")
        if path.suffix.lower() in ENDINGS and not path.name.startswith(".") and path.is_file()
    )


def keep(vault: Vault) -> Report:
    """Bring the database in step with the files, and find what was not found before."""
    report, database, finder = Report(), vault.database, Finder(vault)
    known = {path: number for number, path in database.execute("SELECT playlist_id, file_path FROM cx_playlist")}  # fmt: skip
    seen = set()
    for path in files_in(vault.playlists):
        stored = unicodedata.normalize("NFC", path.relative_to(vault.root).as_posix())
        seen.add(stored)
        try:
            content = path.read_bytes()
            playlist = read(content, path.stem)
        except OSError as error:
            report.failed.append((stored, error.strerror or str(error)))
            continue
        except QvideoError as error:
            report.failed.append((stored, str(error)))
            continue
        content = _find(finder, playlist, path, content)
        if _write(database, known.get(stored), stored, playlist, content):
            report.changed.append(playlist.title)
            report.lost += sum(entry.video_id is None for entry in playlist.entries)
    for stored in known.keys() - seen:
        with database:
            [(title,)] = database.execute("SELECT title FROM cx_playlist WHERE file_path = ?", (stored,))  # fmt: skip
            database.execute("DELETE FROM cx_playlist WHERE file_path = ?", (stored,))
        report.gone.append(title)
    return report


def _find(finder: Finder, playlist: Playlist, path: Path, content: bytes) -> bytes:
    """Find the entries; the file's content, once their fingerprints are in it."""
    more = False
    for entry in playlist.entries:
        entry.video_id = finder.find(entry, path.parent)
        if entry.video_id is not None and not entry.film:
            entry.know(finder.film(entry.video_id))
            more = True
    if not more:
        return content
    try:
        if path.read_bytes() == content:  # (nobody has changed it meanwhile)
            write_text(path, text(playlist.said))
        return path.read_bytes()
    except OSError:
        return content  # it cannot be written: they are found again the next time


def _write(
    database: sqlite3.Connection,
    number: int | None,
    stored: str,
    playlist: Playlist,
    content: bytes,
) -> bool:
    """Write its rows; whether anything in it is different."""
    head = (playlist.title, playlist.creator or None, playlist.note or None, playlist.query or None, playlist.sort or None)  # fmt: skip
    lines = [
        (place, one.video_id, one.title or None, one.creator or None, one.length, one.location or None, FILM + one.film if one.film else None)
        for place, one in enumerate(playlist.entries, start=1)
    ]  # fmt: skip
    columns = "position, video_id, title, creator, length_seconds, location, identifier"
    before = database.execute("SELECT title, creator, annotation, query, sort FROM cx_playlist WHERE playlist_id = ?", (number,)).fetchone()  # fmt: skip
    same = before is not None and tuple(before) == head
    same = same and lines == [
        tuple(row) for row in database.execute(f"SELECT {columns} FROM cx_playlist_entry WHERE playlist_id = ? ORDER BY 1", (number,))
    ]  # fmt: skip
    sha256 = hashlib.sha256(content).hexdigest()
    with database:
        if same:
            database.execute("UPDATE cx_playlist SET file_sha256 = ? WHERE playlist_id = ?", (sha256, number))  # fmt: skip
            return False
        if number is None:
            [(number,)] = database.execute(
                "INSERT INTO cx_playlist (file_path, file_sha256, title) VALUES (?, ?, ?) RETURNING playlist_id",
                (stored, sha256, playlist.title),
            ).fetchall()
        database.execute(
            "UPDATE cx_playlist SET file_sha256 = ?, title = ?, creator = ?, annotation = ?, query = ?, sort = ? WHERE playlist_id = ?",
            (sha256, *head, number),
        )
        database.execute("DELETE FROM cx_playlist_entry WHERE playlist_id = ?", (number,))
        database.executemany(
            f"INSERT INTO cx_playlist_entry (playlist_id, {columns}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(number, *line) for line in lines],
        )
    return True


# --- made and changed in the served page ---------------------------------------------------------------


@dataclass
class Asked:
    """A playlist as the page wants it. `file` and `mark`, the start of its fingerprint: which it was, and as what the page knew
    it; None for a new one. `items`: videos by their marks, and what is not in the vault as `{title, creator}`.
    """

    title: str
    note: str = ""
    query: str = ""
    sort: str = ""
    items: list[str | dict[str, str]] = field(default_factory=list)
    file: str | None = None
    mark: str = ""


def put(vault: Vault, asked: Asked) -> str:
    """Write it into its file, and say which that is. Whatever else the file says stays, also of its videos. Told twice, it is done
    once."""
    if asked.file is None:
        path, number, content = free(vault, asked.title), None, b""
        was = Playlist({"playlist": {"title": asked.title}}, asked.title)
    else:
        path, number, content = _there(vault, asked.file)
        was = read(content, path.stem)
        places = vault.database.execute("SELECT video_id FROM cx_playlist_entry WHERE playlist_id = ? ORDER BY position", (number,))  # fmt: skip
        for entry, (one,) in zip(was.entries, places.fetchall()):
            entry.video_id = one
    entries = [] if asked.query else _entries(vault, asked, was.entries)
    _describe(was, asked, entries)
    written = text(was.said)
    if asked.file is None:
        for one in (vault.root / file for (file,) in vault.database.execute("SELECT file_path FROM cx_playlist WHERE title = ?", (asked.title,)).fetchall()):  # fmt: skip
            if one.is_file() and one.read_bytes() == written.encode():
                return str(one.relative_to(vault.root).as_posix())
    elif written.encode() == content:
        return asked.file
    else:
        _same(content, asked.mark, was.title)
        if asked.title != was.title and _named_after(path, was.title):
            path = free(vault, asked.title, path.parent, path.suffix)
    write_text(path, written)
    stored: str = unicodedata.normalize("NFC", path.relative_to(vault.root).as_posix())
    if number is not None and stored != asked.file:
        with vault.database as database:
            database.execute("UPDATE cx_playlist SET file_path = ? WHERE playlist_id = ?", (stored, number))  # fmt: skip
        (vault.root / str(asked.file)).unlink(missing_ok=True)
    now = read(written.encode(), path.stem)
    now.entries = entries
    _write(vault.database, number, stored, now, written.encode())
    return stored


def remove(vault: Vault, file: str, mark: str) -> None:
    """Take one away, if it is still as the page knew it. One that is gone already is gone."""
    try:
        path, number, content = _there(vault, file)
    except QvideoError:
        return
    _same(content, mark, path.stem)
    path.unlink()
    with vault.database as database:
        database.execute("DELETE FROM cx_playlist WHERE playlist_id = ?", (number,))


def _there(vault: Vault, file: str) -> tuple[Path, int, bytes]:
    """The file of one that is known, its number, and what is in it."""
    row = vault.database.execute("SELECT playlist_id FROM cx_playlist WHERE file_path = ?", (file,)).fetchone()  # fmt: skip
    path = vault.root / file
    try:
        if row:
            return path, row[0], path.read_bytes()
    except OSError:
        pass
    raise QvideoError(f"{PurePosixPath(file).name} is not in the folder Playlists any more.")


def _same(content: bytes, mark: str, title: str) -> None:
    if not mark or not hashlib.sha256(content).hexdigest().startswith(mark):
        raise QvideoError(f"“{title}” was changed in its file meanwhile. It is shown as the file has it now; your last change is not in it.")  # fmt: skip


def _named_after(path: Path, title: str) -> bool:
    """Whether a file has the name that qvideo would give it."""
    return re.fullmatch(rf"{re.escape(naming.folder(title))}(?: \d+)?", path.stem) is not None


def _describe(playlist: Playlist, asked: Asked, entries: list[Entry]) -> None:
    """Say what is different. What a person wrote in another way, and means the same, stays."""
    said = playlist.said["playlist"]
    if asked.title != playlist.title:
        said["title"] = asked.title
    if asked.note != playlist.note:
        said["annotation"] = asked.note
        if not asked.note:
            del said["annotation"]
    if (asked.query, asked.sort) != (playlist.query, playlist.sort):
        said.pop("query", None)
        said.pop("sort", None)
        mine = {"query": asked.query, "sort": asked.sort}
        others = said.get("extension") if isinstance(said.get("extension"), dict) else {}
        said["extension"] = {**others, APP: [{name: one for name, one in mine.items() if one}]}
    if asked.query:
        said.pop("track", None)
    else:
        said["track"] = [one.said for one in entries]


def _entries(vault: Vault, asked: Asked, there: list[Entry]) -> list[Entry]:
    """What is to be on it, in its order: as the file says it already, where it does."""
    held: dict[Any, list[Entry]] = defaultdict(list)
    for entry in there:
        held[entry.video_id or (entry.title, entry.creator)].append(entry)
    wanted = []
    for item in asked.items:
        if isinstance(item, str):
            one = Finder(vault).by_mark(item)
            entry = Entry.of({"title": "?", "identifier": FILM + item} if one is None else track(vault.database, one))  # fmt: skip
        else:
            one = None
            entry = Entry.of({name: value for name, value in item.items() if value})
        entry.video_id = one
        same = held[one or (entry.title, entry.creator)]
        wanted.append(same.pop(0) if same else entry)
    return wanted
