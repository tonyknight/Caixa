"""Whether what a source knows is what is here: the right one, or none (D25; Rules, section 14)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Collection, Iterable, Mapping, Sequence

from qaudio import names

EDITION = re.compile(
    r"\s*[(\[][^()\[\]]*\b(?:re-?master(?:ed)?|deluxe|edition|expanded|bonus|anniversary|version|explicit|clean|mono|stereo"
    r"|re-?issue|special|collector'?s)\b[^()\[\]]*[)\]]$",
    re.IGNORECASE,
)
SHORT = re.compile(r"\s+-\s+(single|ep)$", re.IGNORECASE)  # as Apple Music writes them
MORE = re.compile(r"\s*[(\[][^()\[\]]*[)\]]$|\s+-\s+[^-]*\b(?:re-?master(?:ed)?|version|mix|edit|live)\b[^-]*$|\s+-\s+from\s.*$", re.IGNORECASE)  # fmt: skip
BETWEEN = re.compile(r"\s*[&+,/;]\s*|\s+(?:and|with|feat|ft|featuring|vs|duet with)\b\.?\s*", re.IGNORECASE)  # fmt: skip
LIKELY = 16  # letters of a title: a shorter one says less, and a longer one is written in more ways
PAGE = re.compile(r"https?://(?:www\.|m\.)?(?:musicbrainz\.org/artist/(?P<number>[0-9a-fA-F-]{36})|wikidata\.org/wiki/(?P<entity>Q\d+))\b")  # fmt: skip


@dataclass
class Here:
    """An album in the vault."""

    key: str  # what makes it one album
    title: str
    year: int | None = None
    number: str | None = None  # MusicBrainz's for the album, as the tags have it
    cover: str | None = None  # the picture it has


@dataclass
class Wanted:
    """Who or what is to be looked up."""

    kind: str  # 'artist', 'show' or 'album'
    name: str
    key: str  # what it is known by here
    keys: frozenset[str] = frozenset()  # how the ways to write it are compared
    recordings: int = 0
    number: str | None = None  # at MusicBrainz: from the tags, or chosen by the owner
    entity: str | None = None  # at Wikidata: chosen by the owner
    chosen: bool = False  # whether the owner said so
    albums: list[Here] = field(default_factory=list)
    songs: list[str] = field(default_factory=list)  # titles of theirs, those that tell the most
    few: bool = False  # nothing of their own here: only their songs can tell who they are
    years: tuple[int, int] | None = None  # of a show's episodes
    picture: str | None = None  # the one that is here


def bare(title: str) -> str:
    """An album's title without what says which edition it is."""
    before = None
    while title != before:
        before, title = title, SHORT.sub("", EDITION.sub("", title)) or title
    return title


def song(title: str) -> str:
    """A song's title without its guests, and without what says which recording of it this is."""
    before = None
    title = names.guests(title, title=True)[0]
    while title != before:
        before, title = title, MORE.sub("", title) or title
    return title


def choice(titles: Iterable[str], many: int) -> list[str]:
    """So many of these titles of songs, each once: those that are likely to find the song, and only that one."""
    some = {names.key(one): one for one in sorted(map(song, titles), reverse=True)}
    some.pop("", None)
    return sorted(some.values(), key=lambda one: (abs(len(one) - LIKELY), one))[:many]


def together(name: str) -> list[str]:
    """The names of those who are credited together, as in `Ana Reis & Rui Prado`; a name alone is one of one."""
    return [bare for one in BETWEEN.split(name) if (bare := one.strip())]


def same_act(wanted: Wanted, credit: Sequence[Mapping[str, Any]], said: str) -> bool:
    """Whether those credited with a song, as `said`, are who is meant here."""
    if names.key(said) in wanted.keys:
        return True
    if len(credit) == 1:
        return same_name(wanted.keys, credit[0])
    here = {names.key(one) for one in together(wanted.name)}
    return here == {names.key(one["name"]) for one in credit}


def same_name(keys: Collection[str], said: Mapping[str, Any]) -> bool:
    """Whether someone at MusicBrainz is called one of these."""
    return any(names.key(one) in keys for one in (said["name"], *said.get("also", [])))


def page(address: str) -> tuple[str | None, str | None]:
    """Who the page is about that the owner gave: a number at MusicBrainz, or an entity at Wikidata."""
    found = PAGE.match(address.strip())
    return (found["number"] and found["number"].lower(), found["entity"]) if found else (None, None)


def page_of(who: str) -> str:
    """The page of someone, by their number at MusicBrainz, or their entity at Wikidata."""
    if re.fullmatch(r"Q\d+", who):
        return f"https://www.wikidata.org/wiki/{who}"
    return f"https://musicbrainz.org/artist/{who}"


def theirs(here: Iterable[Here], known: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The albums here that are among an artist's: by the album's key, what is known of it. One whose title
    they used several times, and whose year tells none of them, is left out."""
    by_number = {one["id"]: one for one in known}
    by_title: dict[str, list[dict[str, Any]]] = {}
    for one in known:
        by_title.setdefault(names.key(one["title"]), []).append(one)
    found = {}
    for album in here:
        some = [by_number[album.number]] if album.number in by_number else (
            by_title.get(names.key(album.title)) or by_title.get(names.key(bare(album.title))) or []
        )  # fmt: skip
        if len(some) > 1:
            some = _told(album, some)
        if len(some) == 1:
            found[album.key] = some[0]
    return found


def has_any(here: Iterable[Here], known: Sequence[dict[str, Any]]) -> set[str]:
    """The keys of the albums here whose title is among an artist's."""
    titles = {names.key(one["title"]) for one in known}
    numbers = {one["id"] for one in known}
    return {
        one.key for one in here
        if one.number in numbers or names.key(one.title) in titles or names.key(bare(one.title)) in titles
    }  # fmt: skip


def _told(album: Here, some: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Which of several with one title it is: that of its year, else that of its kind."""
    that_year = [one for one in some if album.year and one.get("first", "")[:4] == str(album.year)]
    if len(that_year) == 1:
        return that_year
    short = SHORT.search(album.title)
    kind = {"single": "Single", "ep": "EP"}[short[1].lower()] if short else "Album"
    return [one for one in that_year or some if one.get("type") == kind and not one.get("kinds")]


def right(albums: Sequence[set[str]]) -> int | None:
    """Which of several with one name it is, by the albums here that each has: the one that has any; of
    several, the one that has all that the others have, and more. None: nobody can say."""
    if not any(albums):
        return None
    best = max(range(len(albums)), key=lambda one: len(albums[one]))
    sure = all(other < albums[best] for one, other in enumerate(albums) if one != best)
    return best if sure else None
