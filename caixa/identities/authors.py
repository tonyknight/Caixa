"""Documents' authors as names found for identities (D23, D24).

An author is the name a PDF carries; for the box it is a name found for an identity, matched like any
other source's. `sync_authors` runs before the document pages are drawn, so at the end of every
import, reading and correction. Each author with documents and no identity yet is linked, in this
order, to:

1. its found name's identity, when that was matched (one kept as a tag is left alone);
2. the identity of exactly the same name or alias, as the box knew it already;

and otherwise waits as a found name (`source` `author`, `pending`), with its documents, until the
owner matches it, makes it a new identity, or keeps it as a tag. **No identity is created here**, and
none gets a kind or a category: that includes names in the owner's organized file names (they are
trusted as names, not as identities that exist), which wait with the closest identity offered.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from caixa.box import Box
from caixa.identities import fold
from caixa.master import Master


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _found(master: Master, name: str) -> Optional[tuple[int, str, Optional[int]]]:
    row = master.connection.execute(
        "SELECT id, status, person_id FROM found_names WHERE source = 'author' AND normalized = ?",
        (fold(name),),
    ).fetchone()
    return (int(row[0]), str(row[1]), row[2]) if row else None


def _wait(
    master: Master,
    author_id: int,
    name: str,
    found: Optional[int],
    found_map: Optional[dict[str, tuple[int, str, Optional[int]]]] = None,
) -> None:
    """The author waits as a pending found name, with its documents."""
    db = master.connection
    key = fold(name)
    if found is None:  # (another drawing may have added it meanwhile: then that one is it)
        db.execute(
            "INSERT OR IGNORE INTO found_names (name, normalized, source, created_at) "
            "VALUES (?, ?, 'author', ?)",
            (name, key, _now()),
        )
        found = int(db.execute(
            "SELECT id FROM found_names WHERE source = 'author' AND normalized = ?", (key,)
        ).fetchone()[0])  # fmt: skip
        if found_map is not None:
            found_map[key] = (found, "pending", None)
    db.execute(
        "DELETE FROM found_name_items WHERE found_name_id = ? AND role = 'author' "
        "AND item_id NOT IN (SELECT item_id FROM documents WHERE author_id = ?)",
        (found, author_id),
    )
    db.execute(
        "INSERT OR IGNORE INTO found_name_items (found_name_id, item_id, role) "
        "SELECT ?, item_id, 'author' FROM documents WHERE author_id = ?",
        (found, author_id),
    )


def sync_authors(master: Master) -> None:
    """Link every author with documents to the identity it is, or let it wait (see the module text)."""
    from caixa.documents.people import _names, match

    db = master.connection
    authors = db.execute(
        "SELECT a.id, a.name FROM authors a WHERE a.person_id IS NULL "
        "AND EXISTS (SELECT 1 FROM documents d WHERE d.author_id = a.id) ORDER BY a.id"
    ).fetchall()
    if not authors:
        return
    names = _names(master)
    found_map: dict[str, tuple[int, str, Optional[int]]] = {
        str(norm): (int(fid), str(status), int(pid) if pid is not None else None)
        for fid, norm, status, pid in db.execute(
            "SELECT id, normalized, status, person_id FROM found_names WHERE source = 'author'"
        )
    }
    for author_id, name in authors:
        name = str(name)
        key = fold(name)
        found = found_map.get(key)
        if found is not None and found[1] == "tag":
            continue
        person: Optional[int] = None
        if found is not None and found[1] == "matched" and found[2] is not None:
            person = int(found[2])
        if person is None:
            person = match(master, name, names=names)
        if person is None:
            _wait(master, int(author_id), name, found[0] if found else None, found_map=found_map)
            continue
        db.execute("UPDATE authors SET person_id = ? WHERE id = ?", (person, author_id))
        if found is not None and found[1] != "matched":
            db.execute(
                "UPDATE found_names SET status = 'matched', person_id = ?, decided_at = ? "
                "WHERE id = ?",
                (person, _now(), found[0]),
            )
            found_map[key] = (found[0], "matched", person)


def identify(master: Master, name: str, *typed: str) -> tuple[str, int, bool]:
    """The identity an author typed by the owner is: `(its name, its id, whether it was made)`. An
    identity of exactly that name or alias (accents and case aside) is the one; otherwise a new
    identity of that name is made (no kind, no category: it waits as Unassigned). `ValueError` when
    two identities share the name, as the owner must say which. `typed` are the other ways the owner
    wrote it (before it was tidied for a file name), tried for an identity first."""
    from caixa.documents.people import _fold, _names

    named = _names(master)
    person: Optional[int] = None
    for way in (*typed, name):
        key = _fold(way)
        if key in named and named[key] is None:
            raise ValueError(
                f"More than one identity is called '{way}': write the full name of the one you mean."
            )
        person = named.get(key)
        if person is not None:
            break
    made = person is None
    if person is None:
        person = master.add_person(name)
    row = master.connection.execute("SELECT name FROM people WHERE id = ?", (person,)).fetchone()
    return str(row[0]), int(person), made


def assign(master: Master, name: str, person_id: int) -> None:
    """The author called `name` (the identity's own name) belongs to this identity, and its found
    name, if it waited or was kept as a tag, is matched to it: the owner has said who it is."""
    from caixa.documents import records

    db = master.connection
    author = records.find_author(master, name)
    if author is not None:
        db.execute("UPDATE authors SET person_id = ? WHERE id = ?", (person_id, author))
    db.execute(
        "UPDATE found_names SET status = 'matched', person_id = ?, decided_at = ? "
        "WHERE source = 'author' AND normalized = ? AND status <> 'matched'",
        (person_id, _now(), fold(name)),
    )


def match(box: Box, master: Master, found_id: int, person_id: int) -> list[tuple[str, str]]:
    """Match a found author name to an identity: the name becomes `matched`; its author takes the
    identity and its name (renamed, or merged into the author that has that name already), so its
    folders follow; the old name becomes one of the identity's names, so later documents by it are
    theirs by themselves. Returns the files moved, for undo."""
    from caixa.documents import authors, records

    db = master.connection
    row = db.execute("SELECT name, source FROM found_names WHERE id = ?", (found_id,)).fetchone()
    if row is None or str(row[1]) != "author":
        raise KeyError(found_id)
    person = db.execute("SELECT name FROM people WHERE id = ?", (person_id,)).fetchone()
    if person is None:
        raise KeyError(person_id)
    found_name, identity = str(row[0]), str(person[0])
    moves: list[tuple[str, str]] = []
    author = records.find_author(master, found_name)
    if author is not None:
        current = str(db.execute("SELECT name FROM authors WHERE id = ?", (author,)).fetchone()[0])
        if current != identity:
            taken = records.find_author(master, identity)
            if taken is not None and taken != author:
                moves = authors.merge(box, master, author, taken)
                author = taken
            else:
                moves = authors.rename(box, master, author, identity)
        db.execute("UPDATE authors SET person_id = ? WHERE id = ?", (person_id, author))
    try:
        master.add_alias(person_id, found_name, "name", service="pdf")
    except ValueError:  # the name is another identity's already: the match still stands
        pass
    db.execute(
        "UPDATE found_names SET status = 'matched', person_id = ?, decided_at = ? WHERE id = ?",
        (person_id, _now(), found_id),
    )
    return moves


def follow(box: Box, master: Master, person_id: int) -> list[tuple[str, str]]:
    """Every author of an identity takes the identity's name (after the identity was renamed, or
    another merged into it): renamed, or merged into the author that has that name already, so its
    documents are filed again. Returns the files moved, for undo."""
    from caixa.documents import authors, records

    db = master.connection
    row = db.execute("SELECT name FROM people WHERE id = ?", (person_id,)).fetchone()
    if row is None:
        return []
    identity = str(row[0])
    moves: list[tuple[str, str]] = []
    for author_id, name in db.execute(
        "SELECT id, name FROM authors WHERE person_id = ? ORDER BY id", (person_id,)
    ).fetchall():
        if str(name) == identity:
            continue
        taken = records.find_author(master, identity)
        if taken is not None and taken != author_id:
            moves += authors.merge(box, master, int(author_id), taken)
            db.execute("UPDATE authors SET person_id = ? WHERE id = ?", (person_id, taken))
        else:
            moves += authors.rename(box, master, int(author_id), identity)
    return moves


def off_name(master: Master) -> list[int]:
    """The identities that have an author under another name than their own (merged before an
    identity's documents followed it): each would be refiled by `follow`."""
    return [
        int(r[0])
        for r in master.connection.execute(
            "SELECT DISTINCT p.id FROM authors a JOIN people p ON p.id = a.person_id "
            "WHERE a.name <> p.name ORDER BY p.id"
        )
    ]


__all__ = ["assign", "follow", "identify", "match", "off_name", "sync_authors"]
