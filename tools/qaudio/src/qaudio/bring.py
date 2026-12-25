"""Names brought together and apart in a vault (Rules, section 6): when `names.yaml` says something new, when
two names turn out to have the same number at MusicBrainz, and what is only probably one."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from qaudio import answers, names
from qaudio.answers import Answers
from qaudio.everyone import Everyone
from qaudio.vault import Vault

SHORTEST = 8  # letters of a name that may be written wrong in one of them
LONG = 16  # and in two


def follow(vault: Vault) -> bool:
    """Do what `names.yaml` says, when that is not what it said the last time; whether it is. The recordings
    that this concerns are marked, to be read again."""
    said, database = answers.read(vault.folder / answers.FILE), vault.database
    [(before,)] = database.execute("SELECT names_said FROM cx_vault")
    if said.text() == before:
        return False
    old = answers.of(before)
    with database:
        changed = _changed(database, old, said)
        parts = _parts(database, changed, said)
        for key, rows in parts.items():
            _one(database, key, rows)
        again = set(changed)
        for some, other in ((old.several, said.several), (said.several, old.several)):
            for name, who in some.items():
                if other.get(name) != who:
                    again |= {
                        one.name_id
                        for one in map(Everyone(database, said).find, (name, *who))
                        if one and one.name_id
                    }
        again |= {name_id for rows in parts.values() for name_id, _spelling in rows}
        read_again(database, again)
        for name_id, key, link in database.execute(
            "SELECT name_id, name_key, link FROM cx_name"
        ).fetchall():
            if said.link(key) != link:
                database.execute(
                    "UPDATE cx_name SET link = ? WHERE name_id = ?", (said.link(key), name_id)
                )
        database.execute("UPDATE cx_vault SET names_said = ?", (said.text(),))
    return True


def _changed(database: sqlite3.Connection, old: Answers, said: Answers) -> set[int]:
    """The names of which a spelling belongs elsewhere than before, or is shown otherwise."""
    return {
        name_id
        for name_id, spelling in database.execute("SELECT name_id, spelling FROM cx_spelling")
        if (key := said.key(spelling)) != (before := old.key(spelling))
        or said.chosen.get(key) != old.chosen.get(before)
    } | {
        one.name_id for some in (*old.different, *said.different) for name in some
        if (some in old.different) != (some in said.different) and (one := Everyone(database, old).find(name)) and one.name_id
    }  # fmt: skip


def _parts(
    database: sqlite3.Connection, changed: set[int], said: Answers
) -> dict[str, list[tuple[int, str]]]:
    """Where each spelling of these names belongs now: by the key of a name, its rows so far."""
    parts: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for name_id in sorted(changed):
        for (spelling,) in database.execute(
            "SELECT spelling FROM cx_spelling WHERE name_id = ? ORDER BY uses DESC, spelling",
            (name_id,),
        ):
            parts[said.key(spelling)].append((name_id, spelling))
    # A name that nothing was changed about may be one of them now.
    for key in list(parts):
        for name_id in {
            row
            for row, in database.execute("SELECT name_id FROM cx_name WHERE name_key = ?", (key,))
        } - changed:
            parts[key] += [
                (name_id, spelling)
                for spelling, in database.execute(
                    "SELECT spelling FROM cx_spelling WHERE name_id = ?", (name_id,)
                )
            ]
    return parts


def _one(database: sqlite3.Connection, key: str, rows: list[tuple[int, str]]) -> None:
    """Have these spellings belong to one name with this key."""
    ask = database.execute
    there = ask("SELECT name_id FROM cx_name WHERE name_key = ?", (key,)).fetchone()
    if there is None:
        first, spelling = rows[0]
        others = ask("SELECT count(*) FROM cx_spelling WHERE name_id = ?", (first,)).fetchone()[0]
        if others == sum(
            name_id == first for name_id, _spelling in rows
        ):  # all of it goes there: the name stays the same one
            ask("UPDATE cx_name SET name_key = ? WHERE name_id = ?", (key, first))
            there = (first,)
        else:
            there = (
                ask(
                    "INSERT INTO cx_name (name, name_key, sort_name) VALUES (?, ?, ?)",
                    (spelling, key, names.sort_name(spelling)),
                ).lastrowid,
            )
    for name_id, spelling in rows:
        if name_id != there[0]:
            ask("UPDATE cx_spelling SET name_id = ? WHERE spelling = ?", (there[0], spelling))
            ask(
                "UPDATE cx_credit SET name_id = ? WHERE name_id = ? AND spelling = ?",
                (there[0], name_id, spelling),
            )
    for name_id in {name_id for name_id, _spelling in rows} - {there[0]}:
        if ask("SELECT 1 FROM cx_spelling WHERE name_id = ?", (name_id,)).fetchone() is None:
            _instead(database, name_id, there[0])


def _instead(database: sqlite3.Connection, gone: int, kept: int) -> None:
    """One name takes the place of another, which goes."""
    ask = database.execute
    [(number, sort, name)] = ask(
        "SELECT musicbrainz_id, sort_name, name FROM cx_name WHERE name_id = ?", (gone,)
    )
    ask(
        "UPDATE cx_name SET musicbrainz_id = coalesce(musicbrainz_id, ?) WHERE name_id = ?",
        (number, kept),
    )
    if sort != names.sort_name(name):
        ask("UPDATE cx_name SET sort_name = ? WHERE name_id = ? AND sort_name = name", (sort, kept))
    ask("UPDATE cx_credit SET name_id = ? WHERE name_id = ?", (kept, gone))
    ask("UPDATE cx_spelling SET name_id = ? WHERE name_id = ?", (kept, gone))
    ask("UPDATE cx_recording SET show_id = ? WHERE show_id = ?", (kept, gone))
    ask(
        "UPDATE cx_about SET name_id = ? WHERE name_id = ? AND NOT EXISTS (SELECT 1 FROM cx_about WHERE name_id = ?)",
        (kept, gone, kept),
    )
    # Their albums become one where they are the same, and keep what is known of them where not.
    [(key,)] = ask("SELECT name_key FROM cx_name WHERE name_id = ?", (kept,))
    for release_id, album, old in ask(
        "SELECT release_id, album_key, release_key FROM cx_release WHERE name_id = ?", (gone,)
    ).fetchall():
        edition = old.split("|", 2)[2:]
        new = "|".join([album, key, *edition])
        there = ask("SELECT release_id FROM cx_release WHERE release_key = ?", (new,)).fetchone()
        if there is None:
            ask(
                "UPDATE cx_release SET name_id = ?, release_key = ? WHERE release_id = ?",
                (kept, new, release_id),
            )
        else:
            ask(
                "UPDATE cx_recording SET release_id = ? WHERE release_id = ?",
                (there[0], release_id),
            )
            ask("UPDATE cx_release SET loudness_measured_at = NULL WHERE release_id = ?", there)
            ask("DELETE FROM cx_release WHERE release_id = ?", (release_id,))
    ask("DELETE FROM cx_name WHERE name_id = ?", (gone,))


def join(database: sqlite3.Connection, everyone: Everyone) -> None:
    """Those that turned out to be one while files were read. Within the caller's transaction."""
    for gone, one in everyone.joined:
        assert one.name_id is not None
        _instead(database, gone, one.name_id)
        read_again(database, {one.name_id})
    everyone.joined.clear()


def read_again(database: sqlite3.Connection, who: Iterable[int]) -> None:
    """Mark the recordings of these names, and all of the albums that they are on."""
    for name_id in who:
        database.execute(
            "WITH theirs AS (SELECT recording_id FROM cx_credit WHERE name_id = :who UNION SELECT recording_id FROM cx_recording JOIN"
            " cx_release USING (release_id) WHERE name_id = :who) UPDATE cx_recording SET reader_version = 0 WHERE recording_id IN theirs"
            " OR release_id IN (SELECT release_id FROM cx_recording WHERE recording_id IN theirs)", {"who": name_id},
        )  # fmt: skip


def marked(database: sqlite3.Connection) -> list[str]:
    """The files that are to be read again."""
    return [path for path, in database.execute(
        "SELECT file_path FROM cx_recording WHERE reader_version = 0 AND missing_since IS NULL ORDER BY recording_id")]  # fmt: skip


# --- what is only probably one ----------------------------------------------------------------------------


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
            "SELECT name, name_key, musicbrainz_id, count(recording_id) FROM cx_name LEFT JOIN cx_credit USING (name_id) GROUP BY name_id"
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
