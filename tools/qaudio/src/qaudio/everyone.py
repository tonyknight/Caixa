"""Everyone with a name in a vault: which spellings are one, and how they are shown (Rules, section 6)."""

from __future__ import annotations

import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable

from qaudio import names
from qaudio.answers import Answers


@dataclass(eq=False)
class One:
    """An artist, a show, a composer … however they are written."""

    key: str
    name_id: int | None = None  # in the database
    spellings: Counter[str] = field(default_factory=Counter)  # and how often each is used
    sorts: Counter[str] = field(default_factory=Counter)  # their place in lists, as tags say it
    musicbrainz_id: str | None = None
    chosen: str | None = None  # the name the owner wants shown
    link: str | None = None

    @property
    def shown(self) -> str:
        return self.chosen or best(self.spellings)

    @property
    def sort_name(self) -> str:
        return best(self.sorts) if self.sorts else names.sort_name(self.shown)


def best(spellings: Counter[str]) -> str:
    """The spelling used most; of several, the one with more capitals and accents (but not all in
    capitals), then the first in the alphabet."""

    def marks(text: str) -> int:
        return (
            0
            if text.isupper() and len(text) > 4
            else sum(not one.islower() and one.isalpha() or ord(one) > 127 for one in text)
        )

    return min(spellings, key=lambda one: (-spellings[one], -marks(one), one))


class Everyone:
    def __init__(
        self, database: sqlite3.Connection | None = None, answers: Answers | None = None
    ) -> None:
        self.answers = answers or Answers()
        self._by_key: dict[str, One] = {}
        self._by_number: dict[str, One] = {}  # of MusicBrainz
        self.by_id: dict[int, One] = {}  # by the number in the database
        self.joined: list[tuple[int, One]] = (
            []
        )  # those in the database that turned out to be another
        if database is None:
            return
        for name_id, name, key, sort, number in database.execute(
            "SELECT name_id, name, name_key, sort_name, musicbrainz_id FROM cx_name"
        ):
            one = self.by_id[name_id] = self._new(key)
            one.name_id = name_id
            if sort != names.sort_name(name):
                one.sorts[sort] += 1
            if number:
                one.musicbrainz_id = number
                self._by_number.setdefault(number, one)
        for spelling, name_id, uses in database.execute(
            "SELECT spelling, name_id, uses FROM cx_spelling"
        ):
            self.by_id[name_id].spellings[spelling] = uses
            self._know(self.answers.key(spelling), self.by_id[name_id])

    def _new(self, key: str) -> One:
        return self._know(key, One(key))

    def _know(self, key: str, one: One) -> One:
        """Find them by this key too; and what the owner says of the name counts for them."""
        self._by_key.setdefault(key, one)
        one.chosen = one.chosen or self.answers.chosen.get(key)
        one.link = one.link or self.answers.link(key)
        return one

    @property
    def all(self) -> list[One]:
        return list(dict.fromkeys(self._by_key.values()))

    def by_key(self, key: str) -> One:
        return self._by_key[key]

    def find(self, spelling: str) -> One | None:
        return self._by_key.get(self.answers.key(spelling))

    def of(self, spelling: str, number: str | None = None, sort: str | None = None) -> One:
        """Whose name this is; someone new when nobody has it. The same number is the same one."""
        key = self.answers.key(spelling)
        one, other = self._by_key.get(key), self._by_number.get(number or "")
        if other is not None and other is not one and not self._apart(key, one, other):
            if one is None:
                self._know(key, other)
            else:
                self._join(one, other)
            one = other
        elif one is None:
            one = self._new(key)
        if number and one.musicbrainz_id is None and number not in self._by_number:
            one.musicbrainz_id, self._by_number[number] = number, one
        one.spellings.setdefault(spelling, 0)
        if sort and sort != names.sort_name(spelling):
            one.sorts[sort] += 1
        return one

    def _apart(self, key: str, one: One | None, other: One) -> bool:
        """Whether the owner says that these are two; or MusicBrainz does, with another number for the first."""
        if one is not None and one.musicbrainz_id is not None:
            return True
        return any(
            self.answers.apart(key, there) for there, who in self._by_key.items() if who is other
        )

    def _join(self, one: One, other: One) -> None:
        """Two that had two names are one."""
        for key, who in self._by_key.items():
            if who is one:
                self._by_key[key] = other
        other.chosen, other.link = other.chosen or one.chosen, other.link or one.link
        for spelling, uses in one.spellings.items():
            other.spellings[spelling] += uses
        other.sorts += one.sorts
        if one.name_id is None:
            return
        if other.name_id is None:
            other.name_id = one.name_id
        else:
            self.joined.append((one.name_id, other))
        self.by_id[one.name_id] = other

    def count(self, spellings: Iterable[str]) -> None:
        """These are used once more each."""
        for spelling in spellings:
            self.of(spelling).spellings[spelling] += 1
