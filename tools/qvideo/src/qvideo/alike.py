"""Artists that are perhaps one: written the other way round, or differing in a letter (Rules, section 8). They are listed for the
owner, and change nothing by themselves."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from qvideo import answers, names
from qvideo.answers import Answers
from qvideo.vault import Vault

SHORTEST = 8  # letters of a name that may be written wrong in one of them
LONG = 16  # and in two


@dataclass(frozen=True)
class Pair:
    """Two names that may be one: the one used more, and the other."""

    one: str
    other: str
    uses: tuple[int, int]


def probable(vault: Vault, said: Answers | None = None) -> list[Pair]:
    """Names that are perhaps one, of which the owner has said nothing yet: those used most first."""
    said = said or answers.read(vault.folder / answers.FILE)
    there = {
        key: (name, uses, number)
        for name, key, number, uses in vault.database.execute(
            "SELECT name, name_key, musicbrainz_id, count(video_id) FROM cx_name LEFT JOIN cx_credit USING (name_id) GROUP BY name_id"
        )
    }
    found = set()
    for one, other in _alike([key for key in there if " " not in key]) | _turned(
        {key: name for key, (name, *_) in there.items()}
    ):
        numbers = there[one][2], there[other][2]
        if not said.apart(one, other) and not (all(numbers) and numbers[0] != numbers[1]):
            first, second = sorted((there[one], there[other]), key=lambda it: (-it[1], it[0]))
            found.add(Pair(first[0], second[0], (first[1], second[1])))
    return sorted(found, key=lambda pair: (-sum(pair.uses), pair.one, pair.other))


def _turned(shown: dict[str, str]) -> set[tuple[str, str]]:
    """`Prado, Rui` and `Rui Prado`."""
    found = set()
    for key, name in shown.items():
        last, comma, first = name.partition(",")
        other = names.key(f"{first} {last}")
        if comma and first.strip() and other != key and other in shown:
            found.add((min(key, other), max(key, other)))
    return found


def _alike(keys: list[str]) -> set[tuple[str, str]]:
    """Names of which one letter is another, is missing, or is one too many; in long ones two."""
    found: set[tuple[str, str]] = set()

    def compare(one: str, others: Iterable[str]) -> None:
        for other in others:
            pair = min(one, other), max(one, other)
            if one != other and pair not in found:
                if _differ(one, other, 2 if min(len(one), len(other)) >= LONG else 1):
                    found.add(pair)

    # Two that differ in one letter are the same without it.
    without: dict[str, list[str]] = defaultdict(list)
    for key in keys:
        if len(key) >= SHORTEST:
            for less in _without_one(key):
                compare(key, without[less])
                without[less].append(key)
    # Of two that differ in two letters, the first or the second half differs in one at most.
    halves: dict[tuple[bool, str], list[str]] = defaultdict(list)
    long = [key for key in keys if len(key) >= LONG]
    for key in long:
        middle = len(key) // 2
        for first, half in ((True, key[:middle]), (False, key[middle:])):
            for less in _without_one(half):
                halves[first, less].append(key)
    for key in long:
        near: set[str] = set()
        middle = len(key) // 2
        for at in range(middle - 2, middle + 3):
            for first, half in ((True, key[:at]), (False, key[at:])):
                for less in _without_one(half):
                    near.update(halves.get((first, less), ()))
        compare(key, near)
    return found


def _without_one(text: str) -> set[str]:
    return {text} | {text[:at] + text[at + 1 :] for at in range(len(text))}


def _differ(one: str, other: str, most: int) -> bool:
    """Whether at most so many letters are different. A number that differs says that they are two."""
    if abs(len(one) - len(other)) > most:
        return False
    start = 0
    while start < min(len(one), len(other)) and one[start] == other[start]:
        start += 1
    one, other = one[start:], other[start:]
    while one and other and one[-1] == other[-1]:
        one, other = one[:-1], other[:-1]
    if [c for c in one if c.isdigit()] != [c for c in other if c.isdigit()]:
        return False
    row = list(range(len(other) + 1))
    for number, letter in enumerate(one, start=1):
        before, row[0] = row[0], number
        for place, its in enumerate(other, start=1):
            before, row[place] = row[place], min(
                row[place] + 1, row[place - 1] + 1, before + (letter != its)
            )
        if min(row) > most:
            return False
    return row[-1] <= most
