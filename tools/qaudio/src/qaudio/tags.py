"""What qaudio makes of a file's tags: the values of its columns, who did what, and where each came from
(Schema, section 5)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, NamedTuple, Sequence

from qaudio import dates, episodes, names
from qaudio.raw import Raw, clean, plain, read as read_raw
from qaudio.sound import Sound
from qaudio.words import fold

FILE_NAME = "file name"
FOLDER = "folder"
OLDEST = "ID3v1"

Names = tuple[str, ...]


class Asked(NamedTuple):
    """The tags that say one thing, in the order they are asked."""

    id3: Names
    mp4: Names
    named: Names


def _all(name: str, *id3: str) -> Asked:
    """A tag that has the same name everywhere."""
    return Asked((*id3, f"TXXX:{name}"), (f"----:{name}",), (name,))


TITLE = Asked(("TIT2",), ("©nam",), ("TITLE",))
ALBUM = Asked(("TALB",), ("©alb",), ("ALBUM",))
ARTIST = Asked(("TPE1",), ("©ART",), ("ARTIST",))
ARTISTS = _all("ARTISTS")
TRACK = Asked(("TRCK",), ("trkn",), ("TRACKNUMBER", "TRACK"))
DISC = Asked(("TPOS",), ("disk",), ("DISCNUMBER", "DISC"))
TRACKS = Asked((), (), ("TRACKTOTAL", "TOTALTRACKS"))
DISCS = Asked((), (), ("DISCTOTAL", "TOTALDISCS"))
GENRE = Asked(("TCON",), ("©gen", "gnre"), ("GENRE",))
LYRICS = Asked(("SYLT", "USLT"), ("©lyr",), ("LYRICS", "SYNCEDLYRICS", "UNSYNCEDLYRICS"))
DAY = Asked(("TDRL", "TDRC", "TYER"), ("©day",), ("RELEASEDATE", "DATE", "YEAR"))

TEXTS: dict[str, Asked] = {
    "cx_subtitle": Asked(("TIT3",), ("----:SUBTITLE",), ("SUBTITLE", "VERSION")),
    "cx_grouping": Asked(("GRP1", "TIT1"), ("©grp",), ("GROUPING", "CONTENTGROUP")),
    "cx_comment": Asked(("COMM",), ("©cmt",), ("COMMENT",)),
    "cx_description": Asked(
        ("TDES", "TXXX:DESCRIPTION"), ("ldes", "desc", "©des"), ("DESCRIPTION", "SYNOPSIS")
    ),
    "cx_label": Asked(("TPUB",), ("©pub", "----:LABEL"), ("LABEL", "ORGANIZATION", "PUBLISHER")),
}
CODES: dict[str, tuple[Asked, str]] = {  # what they look like
    "cx_language": (_all("LANGUAGE", "TLAN"), r"(?!(?i:und|xxx)$)[A-Za-z][A-Za-z -]{1,30}"),
    "cx_isrc": (_all("ISRC", "TSRC"), r"[A-Z]{2}[A-Z0-9]{3}[0-9]{7}"),
}
UUID = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
NUMBERS: dict[str, Asked] = {  # of MusicBrainz
    "cx_musicbrainz_recording_id": Asked(
        ("UFID",), ("----:MusicBrainz Track Id",), ("MUSICBRAINZ_TRACKID",)
    ),
    "cx_musicbrainz_track_id": _all("MusicBrainz Release Track Id"),
    "musicbrainz_release_id": _all("MusicBrainz Album Id"),
    "musicbrainz_release_group_id": _all("MusicBrainz Release Group Id"),
}
RELEASE_TYPE = Asked(("TXXX:MusicBrainz Album Type", "TXXX:RELEASETYPE"), ("----:MusicBrainz Album Type", "----:RELEASETYPE"), ("RELEASETYPE", "MUSICBRAINZ_ALBUMTYPE"))  # fmt: skip
FIRST = _all("ORIGINALDATE", "TDOR", "TORY")
FIRST_YEAR = _all("ORIGINALYEAR")
RECORDED = _all("RECORDINGDATE")
BROADCAST = Asked(("TXXX:BROADCASTDATE", "TXXX:AIRDATE"), ("----:BROADCASTDATE", "----:AIRDATE"), ("BROADCASTDATE", "AIRDATE"))  # fmt: skip
COMPILATION = Asked(("TCMP", "TXXX:COMPILATION"), ("cpil",), ("COMPILATION",))
BPM = Asked(("TBPM",), ("tmpo", "----:BPM"), ("BPM",))
RATING = _all("RATING", "POPM")
PURCHASED = Asked((), ("purd",), ("PURCHASEDATE",))

ROLES: dict[str, Asked] = {
    "album_artist": Asked(("TPE2", "TXXX:ALBUMARTIST"), ("aART",), ("ALBUMARTIST",)),
    "composer": Asked(("TCOM",), ("©wrt", "©com"), ("COMPOSER",)),
    "lyricist": _all("LYRICIST", "TEXT"),
    "arranger": _all("ARRANGER"),
    "conductor": Asked(("TPE3",), ("©con", "----:CONDUCTOR"), ("CONDUCTOR",)),
    "performer": _all("PERFORMER"),
    "remixer": _all("REMIXER", "TPE4"),
    "producer": _all("PRODUCER"),
    "engineer": _all("ENGINEER"),
    "host": _all("HOST"),
    "cast": _all("CAST"),
    "writer": _all("WRITER"),
    "director": Asked(("TXXX:DIRECTOR",), ("©dir", "----:DIRECTOR"), ("DIRECTOR",)),
    "station": Asked(("TRSN", "TXXX:STATION"), ("tvnn", "----:STATION"), ("STATION", "NETWORK")),
}
SHOW = Asked(("TXXX:SHOW",), ("tvsh", "----:SHOW"), ("SHOW",))
SORTS = {
    "artist": Asked(
        ("TSOP", "XSOP", "TXXX:ARTISTSORT"), ("soar", "----:ARTISTSORT"), ("ARTISTSORT",)
    ),
    "album_artist": Asked(
        ("TSO2", "TXXX:ALBUMARTISTSORT"), ("soaa", "----:ALBUMARTISTSORT"), ("ALBUMARTISTSORT",)
    ),
}
IDS = {"artist": _all("MusicBrainz Artist Id"), "album_artist": _all("MusicBrainz Album Artist Id")}
CREW = {"producer": "producer", "arranger": "arranger", "engineer": "engineer", "mix": "engineer", "mixer": "engineer",
        "remixer": "remixer", "dj-mix": "remixer", "conductor": "conductor"}  # fmt: skip
YES = {"1": 1, "true": 1, "yes": 1, "0": 0, "false": 0, "no": 0}
WITH_DETAIL = re.compile(r"(?P<who>.*\S)\s*\((?P<detail>[^()]+)\)")
DISC_IN_NAME = re.compile(
    r"(?P<album>.*\S?)(?:\s*[(\[]\s*(?:disc|disk|cd)\s*(?P<a>\d{1,2})(?:\s+of\s+\d+)?(?:\s*[:\-–][^)\]]*)?[)\]]"
    r"|[\s,:\-–]+(?:disc|disk|cd)\s*(?P<b>\d{1,2})(?:\s+of\s+\d+)?)",
    re.IGNORECASE,
)


class Credit(NamedTuple):
    role: str
    name: str  # as written
    detail: str | None = None


@dataclass
class Tags:
    values: dict[str, Any] = field(default_factory=dict)  # by the names of the columns
    credits: list[Credit] = field(default_factory=list)
    genres: list[str] = field(default_factory=list)
    lyrics: str | None = None
    sort_names: dict[str, str] = field(default_factory=dict)  # by the name as written
    musicbrainz_ids: dict[str, str] = field(default_factory=dict)
    sources: dict[str, str] = field(default_factory=dict)  # which tag said it
    conflicts: dict[tuple[str, str], str] = field(
        default_factory=dict
    )  # (what, the tag): what it said instead
    also: list[str] = field(default_factory=list)  # what else could be an episode's show
    of_many: bool = False  # the album's artist is `Various Artists`
    cover: bytes | None = None
    picture: str | None = None  # the same, by the start of its SHA-256

    def of(self, role: str) -> list[str]:
        return [one.name for one in self.credits if one.role == role]


def read(path: Path, sound: Sound, shows: bool = False, folders: Sequence[str] = ()) -> Tags:
    """The tags of a file; `shows`: in a vault for spoken word, where they are read as an episode's. `folders`: those it lies
    in, which may be called after its show."""
    return make(read_raw(path, sound), path.stem, shows, folders)


def make(raw: Raw, stem: str, shows: bool = False, folders: Sequence[str] = ()) -> Tags:
    return _Reader(raw, stem, shows, folders).tags


class _Reader:
    def __init__(self, raw: Raw, stem: str, shows: bool, folders: Sequence[str]) -> None:
        self.raw, self.stem, self.shows, self.folders = raw, stem, shows, folders
        self.year: tuple[str, str] | None = (
            None  # of an album that is the show in one year, and the tag
        )
        self.show_is_album = False
        self.tags = Tags(cover=raw.cover)
        if raw.cover:
            self.tags.picture = hashlib.sha256(raw.cover).hexdigest()[:16]
        self.title()
        self.people()
        self.album()
        self.numbers()
        self.dates()
        for column, asked in TEXTS.items():
            self.put(
                column, asked, lambda said: "\n".join(said) if column == "cx_comment" else said[0]
            )
        self.genres()
        # Lyrics that say when each line is sung say more.
        self.tags.lyrics = self.ask("lyrics", LYRICS, lambda said: "\n".join(said), conflicts=False)

    # --- asking ---

    def said(self, asked: Asked, oldest: bool = True) -> Iterable[tuple[str, list[str]]]:
        """Each tag that says something: its name, and what it says."""
        wanted: Names = getattr(asked, self.raw.family)
        for name in wanted:
            values = self.raw.values.get(
                plain(name) if self.raw.family != "named" else _named(name)
            )
            if values:
                yield self.written(name), values
        if self.raw.family == "id3" and oldest:
            for name in wanted:
                if name in self.raw.old:
                    yield OLDEST, [self.raw.old[name]]

    def written(self, name: str) -> str:
        key = plain(name) if self.raw.family != "named" else _named(name)
        return self.raw.names.get(key, name).strip()

    def ask(
        self, what: str, asked: Asked, read: Callable[[list[str]], Any], conflicts: bool = True
    ) -> Any:
        """The first answer that can be used. Others that say something else are kept as conflicts."""
        used: Any = None
        for name, values in self.said(asked):
            answer = read(values)
            if answer in (None, "", []):
                continue
            if used is None:
                used = answer
                self.tags.sources[what] = name
            elif conflicts and name != OLDEST and not _agree(used, answer):
                self.tags.conflicts[what, name] = _text(answer)
        return used

    def put(self, column: str, asked: Asked, read: Callable[[list[str]], Any]) -> None:
        answer = self.ask(column, asked, read)
        if answer is not None:
            self.tags.values[column] = answer

    # --- what it is called, and who made it ---

    def title(self) -> None:
        self.put("cx_title", TITLE, lambda said: " ".join(said[0].split()))

    def credit(self, role: str, who: Iterable[str], source: str) -> None:
        there = {names.key(one) for one in self.tags.of(role)}
        for name in who:
            detail = None
            if role in ("performer", "cast") and (found := WITH_DETAIL.fullmatch(name)):
                name, detail = found["who"], found["detail"].strip()
            if not names.nobody(name) and (detail or names.key(name) not in there):
                there.add(names.key(name))
                self.tags.credits.append(Credit(role, name, detail))
                self.tags.sources.setdefault(role, source)

    def people(self) -> None:
        tags = self.tags
        if self.shows:
            self.show()
        own, invited = [], []  # the artists, and their guests
        text = ""
        for name in self.ask("artist", ARTIST, lambda said: said, conflicts=False) or []:
            rest, found = names.guests(name)
            own.append(rest)
            invited += found
            text += f" {name}"
        source = tags.sources.pop("artist", "")
        for name, apart in self.said(ARTISTS):
            if (
                len(apart) > len(own) or not own
            ):  # it keeps those apart that the other has in one text
                there = {names.key(one) for one in invited}
                own = [one for one in apart if names.key(one) not in there]
                source = name
        if not self.shows and "cx_title" in tags.values:
            tags.values["cx_title"], found = names.guests(tags.values["cx_title"], title=True)
            if found:
                here = {names.key(one) for one in own + invited}
                invited += [one for one in found if names.key(one) not in here]
        shown = {names.key(one) for one in tags.of("show")}
        self.credit("artist", [one for one in own if names.key(one) not in shown], source)
        self.credit("guest", invited, source or tags.sources.get("cx_title", ""))
        for role, asked in ROLES.items():
            for name, said in self.said(asked):
                self.credit(role, said, name)
                break
        for name, pairs in self.raw.pairs.items():
            for role, who in pairs:
                known = CREW.get(role.lower())
                if known:
                    self.credit(known, [who], name)
                elif names.nobody(who) is False:
                    tags.credits.append(Credit("performer", who, role or None))
                    tags.sources.setdefault("performer", name)
        if any(names.key(one) in names.MANY for one in tags.of("album_artist")):
            tags.of_many = True
            tags.credits = [one for one in tags.credits if one.role != "album_artist"]
        self.known_by()

    def known_by(self) -> None:
        """The places in lists, and the numbers at MusicBrainz, of the artists."""
        for role in ("album_artist", "artist"):
            who = self.tags.of(role)
            everyone = who + (self.tags.of("guest") if role == "artist" else [])
            for _name, sorts in self.said(SORTS[role]):
                if len(sorts) == len(who) and not any(names.guests(one)[1] for one in sorts):
                    self.tags.sort_names.update(zip(who, sorts))
                break
            for _name, said in self.said(IDS[role]):
                ids = re.findall(UUID, " ".join(said))
                if len(ids) == len(everyone):
                    self.tags.musicbrainz_ids.update(zip(everyone, (one.lower() for one in ids)))
                break

    def show(self) -> None:
        """An episode's show: its artist, else whose the album is, else a tag of its own, else the album."""
        for asked in (ARTIST, ROLES["album_artist"], SHOW, ALBUM):
            for name, said in self.said(asked):
                show, _guests = names.guests(said[0])
                show = episodes.show_and_year(show)[0] if asked is ALBUM else show
                if not episodes.is_show(show):
                    continue
                if self.tags.of("show"):
                    self.tags.also.append(show)
                else:
                    self.credit("show", [show], name)
        here = {names.key(one) for one in self.tags.of("show")}
        for name, said in self.said(ALBUM):
            show, year = episodes.show_and_year(" ".join(said[0].split()))
            if names.key(show) in here:
                self.show_is_album, self.year = True, (year, name) if year else None
            break

    def album(self) -> None:
        found = self.ask(
            "cx_album",
            ALBUM,
            lambda said: None if names.nobody(said[0]) else " ".join(said[0].split()),
        )
        if found is None or self.show_is_album:
            self.tags.sources.pop("cx_album", None)
            return
        if mark := DISC_IN_NAME.fullmatch(found):
            if mark["album"].strip():
                found = mark["album"].strip(" ,:-–")
                self.tags.values["cx_disc_number"] = int(mark["a"] or mark["b"]) or None
                self.tags.sources["cx_disc_number"] = self.tags.sources["cx_album"]
        self.tags.values["cx_album"] = found
        kinds = self.ask(
            "cx_release_type", RELEASE_TYPE, lambda said: "; ".join(one.lower() for one in said)
        )
        if kinds:
            self.tags.values["cx_release_type"] = kinds

    # --- numbers and codes ---

    def numbers(self) -> None:
        values = self.tags.values
        for what, asked, total in (("track", TRACK, TRACKS), ("disc", DISC, DISCS)):
            number, count = f"cx_{what}_number", f"cx_{what}_count"
            by_name = values.pop(number, None), self.tags.sources.pop(number, "")
            self.put(number, asked, lambda said: _number(said[0].split("/")[0]))
            self.put(count, asked, lambda said: _number(said[0].partition("/")[2]))
            if count not in values:
                self.put(count, total, lambda said: _number(said[0]))
            if number not in values and by_name[0]:
                values[number], self.tags.sources[number] = by_name
        self.put("cx_is_compilation", COMPILATION, lambda said: YES.get(said[0].lower()))
        self.put("cx_bpm", BPM, lambda said: _real(said[0]))
        self.put("cx_stars", RATING, self.stars)
        for column, (asked, form) in CODES.items():
            self.put(column, asked, lambda said: _code(said[0], form))
        for column, asked in NUMBERS.items():
            self.put(
                column, asked, lambda said: said[0].lower() if re.fullmatch(UUID, said[0]) else None
            )

    def stars(self, said: list[str]) -> float | None:
        """Up to five, from the many ways they are written."""
        number = _real(said[0])
        if number is None:
            return None
        if "POPM" in self.raw.values and said is self.raw.values["POPM"]:  # 1 to 255
            return float(popularity(int(number)))
        if number < 1:
            return round(number * 10) / 2
        return number if number <= 5 else round(number / 10) / 2 if number <= 100 else None

    # --- when ---

    def dates(self) -> None:
        def first(said: list[str]) -> str | None:
            return next((one for one in map(dates.parse, said) if one), None)

        tags, values = self.tags, self.tags.values
        day_and_year(self.raw.values)
        released, recorded = DAY, RECORDED
        if "TDRL" in self.raw.values:  # then this is when it was recorded
            released, recorded = Asked(("TDRL",), (), ()), _all("RECORDINGDATE", "TDRC")
        self.put("cx_date_broadcast", BROADCAST, first)
        if self.shows and "cx_date_broadcast" not in values:
            self.put("cx_date_broadcast", released, first)
            recorded = RECORDED
        else:
            self.put("cx_date_released", released, first)
        self.put("cx_date_first_released", FIRST, first)
        if "cx_date_first_released" in values:
            for name, said in self.said(FIRST_YEAR):
                year = first(said)
                if year and not dates.agree(year, values["cx_date_first_released"]):
                    tags.conflicts["cx_date_first_released", name] = year
        else:
            self.put("cx_date_first_released", FIRST_YEAR, first)
        self.put("cx_date_recorded", recorded, first)
        self.put("cx_date_purchased", PURCHASED, first)
        order = ["cx_date_first_released", "cx_date_released", "cx_date_recorded"]
        if self.shows:
            self.written_out()
            if self.year and "cx_date_broadcast" not in values:
                values["cx_date_broadcast"], tags.sources["cx_date_broadcast"] = self.year
            order.insert(0, "cx_date_broadcast")
        for column in order:
            if column in values:
                values["cx_date"] = values[column]
                break

    def written_out(self) -> None:
        """An episode's date, number and title, as the title or the file's name has them; and its show, when no tag says it, as
        the file's name has it, or else its folder."""
        values, sources = self.tags.values, self.tags.sources
        stem = clean(self.stem.replace("_", " "))
        if not self.tags.of("show"):
            said = episodes.read(stem, (), True)
            if said.show and said.title:
                self.credit("show", [said.show], FILE_NAME)
            elif show := episodes.of_folders(self.folders):
                self.credit("show", [show], FOLDER)
        for place, text in (("cx_title", values.get("cx_title", "")), (FILE_NAME, stem)):
            if not text:
                continue
            by_file = place == FILE_NAME
            source = FILE_NAME if by_file else sources["cx_title"]
            said = episodes.read(text, self.tags.of("show"), by_file)
            known = values.get("cx_date_broadcast")
            if said.date and (
                known is None or len(known) < len(said.date) and dates.agree(known, said.date)
            ):
                values["cx_date_broadcast"], sources["cx_date_broadcast"] = said.date, source
            if said.number and not values.get("cx_track_number"):
                values["cx_track_number"], sources["cx_track_number"] = said.number, source
            title = said.title or (f"Episode {said.number}" if said.number else "")
            if not by_file:
                show = f"{said.show} " if said.show else ""
                values["cx_title"] = f"{show}{title}".strip() or text
            elif (said.date or said.title != text) and "cx_title" not in values and title:
                values["cx_title"], sources["cx_title"] = title, FILE_NAME

    # --- genres ---

    def genres(self) -> None:
        def apart(said: list[str]) -> list[str]:
            return [one.strip() for text in said for one in re.split(r"[;/]", text) if one.strip()]

        found: dict[str, str] = {}
        for one in self.ask("genre", GENRE, apart, conflicts=False) or []:
            found.setdefault(names.key(one), one)
        self.tags.genres = list(found.values())


def day_and_year(values: dict[str, list[str]]) -> None:
    """ID3v2.3 has the year apart from the day and the month."""
    in_year, day = values.get("TYER", [""])[0], values.get("TDAT", [""])[0]
    if re.fullmatch(r"\d{4}", in_year) and re.fullmatch(r"\d{4}", day):
        values["TYER"][0] = f"{in_year}-{day[2:]}-{day[:2]}"


def popularity(number: int) -> int:
    """The stars of ID3's popularity meter, which goes from 1 to 255."""
    return 1 + sum(number >= step for step in (32, 96, 160, 224))


def _named(name: str) -> str:
    return re.sub(r"[\W_]+", "", name).lower()


def _text(answer: Any) -> str:
    return "; ".join(answer) if isinstance(answer, list) else str(answer)


def _agree(used: Any, other: Any) -> bool:
    """Whether two answers say the same, one perhaps cut short."""
    one, two = fold(_text(used)), fold(_text(other))
    return one.startswith(two) or two.startswith(one)


def _code(text: str, form: str) -> str | None:
    for one in (text, text.replace("-", "").upper()):
        if re.fullmatch(form, one):
            return one
    return None


def _number(text: str) -> int | None:
    text = text.strip()
    return int(text) if re.fullmatch(r"\d{1,5}", text) and int(text) else None


def _real(text: str) -> float | None:
    try:
        number = float(text.replace(",", "."))
    except ValueError:
        return None
    return number if 0 < number < 10000 else None
