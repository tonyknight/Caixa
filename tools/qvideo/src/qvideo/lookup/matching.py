"""Whether what a source knows is what is here: the right one, or none (Rules, section 15)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Collection, Iterable, Mapping, Sequence

from qvideo import names

MORE = re.compile(
    r"\s*[(\[][^()\[\]]*[)\]]$|\s+-\s+[^-]*\b(?:re-?master(?:ed)?|version|mix|edit|live|video)\b[^-]*$|\s+-\s+from\s.*$", re.IGNORECASE
)  # fmt: skip
BETWEEN = re.compile(r"\s*[&+,/;]\s*|\s+(?:and|with|feat|ft|featuring|vs|duet with)\b\.?\s*", re.IGNORECASE)  # fmt: skip
LIKELY = 16  # letters of a title: a shorter one says less, and a longer one is written in more ways
PAGE = re.compile(r"https?://(?:www\.|m\.)?(?:musicbrainz\.org/artist/(?P<number>[0-9a-fA-F-]{36})|wikidata\.org/wiki/(?P<entity>Q\d+))\b")  # fmt: skip


@dataclass
class Wanted:
    """An artist who is to be looked up."""

    name: str
    key: str  # what they are known by here
    keys: frozenset[str] = frozenset()  # how the ways to write them are compared
    videos: int = 0
    number: str | None = None  # at MusicBrainz: from the files, or chosen by the owner
    entity: str | None = None  # at Wikidata: chosen by the owner
    chosen: bool = False  # whether the owner said so
    songs: list[str] = field(default_factory=list)  # titles here, those that tell the most
    picture: str | None = None  # the one that is here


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


def whose(wanted: Wanted, credit: Sequence[Mapping[str, Any]], said: str) -> tuple[str, ...]:
    """Which of those credited with a song, as `said`, are who is meant here: all of them, one of them who has a guest or
    is one, or nobody."""
    everyone = tuple(one["id"] for one in credit)
    if names.key(said) in wanted.keys:
        return everyone
    here = {names.key(one) for one in together(wanted.name)}
    if len(credit) > 1 and here == {names.key(one["name"]) for one in credit}:
        return everyone
    return next(((one["id"],) for one in credit if same_name(wanted.keys, one)), ())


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


def right(songs: Sequence[set[str]]) -> int | None:
    """Which of several with one name it is, by the songs here that each has: the one that has any; of several, the one that
    has all that the others have, and more. None: nobody can say."""
    if not any(songs):
        return None
    best = max(range(len(songs)), key=lambda one: len(songs[one]))
    sure = all(other < songs[best] for one, other in enumerate(songs) if one != best)
    return best if sure else None
