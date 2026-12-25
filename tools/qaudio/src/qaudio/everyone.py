"""Everyone with a name in a vault: which spellings are one, and how they are shown (Rules, section 6)."""

from __future__ import annotations

import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable

from qaudio import names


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
    def __init__(self, database: sqlite3.Connection | None = None) -> None:
        self._by_key: dict[str, One] = {}
        self._by_number: dict[str, One] = {}  # of MusicBrainz
        self.by_id: dict[int, One] = {}  # by the number in the database
        self.all: list[One] = []
        if database is None:
            return
        for name_id, name, key, sort, number, link in database.execute(
            "SELECT name_id, name, name_key, sort_name, musicbrainz_id, link FROM cx_name"
        ):
            one = self.by_id[name_id] = self._new(key)
            one.name_id, one.link = name_id, link
            if sort != names.sort_name(name):
                one.sorts[sort] += 1
            self._numbered(one, number)
        for spelling, name_id, uses in database.execute(
            "SELECT spelling, name_id, uses FROM cx_spelling"
        ):
            self.by_id[name_id].spellings[spelling] = uses
            self._by_key.setdefault(names.key(spelling), self.by_id[name_id])

    def _new(self, key: str) -> One:
        one = One(key)
        self._by_key[key] = one
        self.all.append(one)
        return one

    def _numbered(self, one: One, number: str | None) -> None:
        if number and one.musicbrainz_id is None and number not in self._by_number:
            one.musicbrainz_id, self._by_number[number] = number, one

    def by_key(self, key: str) -> One:
        return self._by_key[key]

    def find(self, spelling: str) -> One | None:
        return self._by_key.get(names.key(spelling))

    def of(self, spelling: str, number: str | None = None, sort: str | None = None) -> One:
        """Whose name this is; someone new when nobody has it."""
        key = names.key(spelling)
        one = self._by_key.get(key)
        if one is None:
            one = self._by_number.get(number or "")
            if one is None:
                one = self._new(key)
            else:
                self._by_key[key] = one
        self._numbered(one, number)
        one.spellings.setdefault(spelling, 0)
        if sort and sort != names.sort_name(spelling):
            one.sorts[sort] += 1
        return one

    def count(self, spellings: Iterable[str]) -> None:
        """These are used once more each."""
        for spelling in spellings:
            self.of(spelling).spellings[spelling] += 1
