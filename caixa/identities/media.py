"""The names of people in what tools keep for the box: its photos and its home videos (Istanbul/Phase1-QfotoIntegration, D9 to D12;
Istanbul/QVideo, D33, D34).

Each name is a found name (`found_names`), so what was decided about it holds: merged, renamed, matched elsewhere, or kept without
an identity. This is what `caixa.photos.people` and `caixa.video.people` do alike: whose a name is, who the owner removed, what is
no longer there, and the list of everyone that is written for the tool.

A found name the owner has not decided about has no `decided_at`, and its alias has the tool as its source; one they decided about
has both of the owner's hand (`caixa.identities.names`).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, NamedTuple, Optional

from caixa import owner as owner_file
from caixa.box import Box
from caixa.identities import fold
from caixa.identities.names import MEDIA, only_in_media
from caixa.master import Master


class Medium(NamedTuple):
    """Where names are found."""

    source: str  # of the found names; and the service that an identity's name is kept under
    by: str  # the source of that name, when nobody decided about it
    key: Callable[[str], str]  # how the tool compares names


class Known:
    """The box's identities, by name and by their other names."""

    def __init__(self, master: Master, medium: Medium) -> None:
        self.master, self.medium = master, medium
        self.names: dict[str, set[int]] = defaultdict(set)
        self.others: dict[str, set[int]] = defaultdict(set)
        for person in master.people():
            self.names[medium.key(person.name)].add(person.id)
        for alias in master.aliases():
            if alias.kind == "name":
                self.others[medium.key(alias.value)].add(alias.person_id)

    def whose(self, name: str) -> Optional[int]:
        """Whose name this is; nobody's when two identities share it."""
        exact = self.master.person_id(name)
        if exact is not None:
            return exact
        for known in (self.names, self.others):
            found = known.get(self.medium.key(name), set())
            if len(found) == 1:
                return next(iter(found))
        return None

    def call(self, person: int, name: str) -> None:
        """This name is one of the person's, as it was found."""
        try:
            self.master.add_alias(
                person, name, "name", service=self.medium.source, source=self.medium.by
            )
        except ValueError:  # it is another's already
            return
        self.others[self.medium.key(name)].add(person)

    def make(self, name: str, category: Optional[str] = None) -> int:
        person = self.master.add_person(name)
        if category:
            self.master.set_category([person], category)
        self.names[self.medium.key(name)].add(person)
        return person


def removed(box: Box, medium: Medium) -> set[str]:
    """The names of whoever the owner removed from the box. One found in the photos is not to come back with the videos."""
    return {
        medium.key(str(entry.get("identifier") or entry.get("person")))
        for entry in owner_file.load(box)["removed"]
        if not entry.get("identifier") or entry.get("service") in (None, *MEDIA)
    }


def found(master: Master, medium: Medium) -> dict[str, Any]:
    """The names found there before, by how they are compared."""
    rows = master.connection.execute("SELECT * FROM found_names WHERE source = ?", (medium.source,))
    return {str(row["normalized"]): row for row in rows}


def keep(
    master: Master,
    medium: Medium,
    name: str,
    status: str,
    person: Optional[int],
    decided: bool = False,
) -> None:
    """Note a name, whose it is, and whether that is the owner's own word."""
    now = datetime.now(timezone.utc).isoformat()
    master.connection.execute(
        "INSERT INTO found_names (name, normalized, source, status, person_id, created_at, decided_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (source, normalized) DO UPDATE "
        "SET status = excluded.status, person_id = excluded.person_id, decided_at = excluded.decided_at",
        (name, fold(name), medium.source, status, person, now, now if decided else None),
    )


def forget(master: Master, medium: Medium, rows: Iterable[Any]) -> None:
    """Names that are there no more, which nobody decided about: an identity that was made for one alone
    goes with it (a name that was misspelt, and is corrected in the files)."""
    idle = only_in_media(master)
    for row in rows:
        if not row["decided_at"]:
            master.connection.execute("DELETE FROM found_names WHERE id = ?", (row["id"],))
            _let_go(master, medium, row, idle)


def release(master: Master, medium: Medium, row: Any) -> None:
    """A name that was somebody's (its row, if it has one) is nobody's: an identity that was made for it alone goes."""
    if row is not None and row["person_id"] is not None:
        idle = only_in_media(master)
        master.connection.execute(
            "UPDATE found_names SET person_id = NULL WHERE id = ?", (row["id"],)
        )
        _let_go(master, medium, row, idle)


def _let_go(master: Master, medium: Medium, row: Any, idle: set[int]) -> None:
    person = row["person_id"]
    if person is None:
        return
    master.connection.execute(
        "DELETE FROM aliases WHERE person_id = ? AND service = ? AND value = ? AND source = ?",
        (person, medium.source, row["name"], medium.by),
    )
    left = master.connection.execute(
        "SELECT 1 FROM found_names WHERE person_id = ?", (person,)
    ).fetchone()
    if person in idle and left is None and master.category(person) is None:
        master.delete_person(person)


def listed(
    master: Master, medium: Medium, names: Iterable[str]
) -> list[tuple[str, tuple[str, ...]]]:
    """Everyone with one of these names, as the tool is told of them: the name of the identity, and all the others it has."""
    theirs: dict[int, list[str]] = defaultdict(list)
    others: dict[int, list[str]] = defaultdict(list)
    whose = {
        key: int(row["person_id"])
        for key, row in found(master, medium).items()
        if row["person_id"] is not None
    }
    for name in dict.fromkeys(names):
        if fold(name) in whose:
            theirs[whose[fold(name)]].append(name)
    for alias in master.aliases():
        if alias.kind == "name" and alias.person_id in theirs:
            others[alias.person_id].append(alias.value)
    known = {person.id: person.name for person in master.people()}
    # A name there is whose it was given to, whoever else has a name like it.
    taken = {medium.key(name): person for person, names in theirs.items() for name in names}
    people = []
    for person, names in sorted(theirs.items(), key=lambda one: known[one[0]].casefold()):
        shown = known[person]
        if taken.setdefault(medium.key(shown), person) != person:
            continue  # (someone else is called that there: this one is shown as the files have them)
        kept = {medium.key(shown): shown}
        for name in (*names, *others[person]):
            if taken.setdefault(medium.key(name), person) == person:
                kept.setdefault(medium.key(name), name)
        people.append((shown, tuple(list(kept.values())[1:])))
    return people


def whose(box: Box, medium: Medium) -> dict[str, str]:
    """`{a name found there, folded: the name of the identity it is}`."""
    if not box.master_path.exists():
        return {}
    with box.master(read_only=True) as master:
        return dict(
            master.connection.execute(
                "SELECT f.normalized, p.name FROM found_names f JOIN people p ON p.id = f.person_id "
                "WHERE f.source = ?",
                (medium.source,),
            ).fetchall()
        )


__all__ = ["Known", "Medium", "forget", "found", "keep", "listed", "release", "removed", "whose"]
