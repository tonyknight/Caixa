"""Documents' authors as identities (D8).

`sync_authors` runs before the document pages are drawn, so at the end of every import, reading and
correction. Each author with documents and no identity yet gets one, in this order:

1. its found name, when that was matched to an identity (one kept as a tag is left alone);
2. the identity of the same name or alias, as the box knew it already;
3. a new identity, a business, when the author is named in one of the owner's organized file names:
   the owner wrote it, so it is trusted;
4. otherwise it waits as a found name (`source` `author`, `pending`), with its documents, until the
   owner matches it, makes it a new identity, or keeps it as a tag.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from caixa.box import Box
from caixa.identities import fold
from caixa.master import Master


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _organized_authors(master: Master) -> set[str]:
    """The folded authors of the owner's organized file names."""
    from caixa.documents.organized import read_organized

    found: set[str] = set()
    for (value,) in master.connection.execute(
        "SELECT DISTINCT value FROM document_fields WHERE field = 'organized' AND value IS NOT NULL"
    ):
        name = read_organized(str(value))
        if name is not None and name.author:
            found.add(fold(name.author))
    return found


def _found(master: Master, name: str) -> Optional[tuple[int, str, Optional[int]]]:
    row = master.connection.execute(
        "SELECT id, status, person_id FROM found_names WHERE source = 'author' AND normalized = ?",
        (fold(name),),
    ).fetchone()
    return (int(row[0]), str(row[1]), row[2]) if row else None


def _new_identity(master: Master, name: str, kind: str) -> int:
    person = master.add_person(name)
    master.connection.execute("UPDATE people SET kind = ? WHERE id = ?", (kind, person))
    return person


def _wait(master: Master, author_id: int, name: str, found: Optional[int]) -> None:
    """The author waits as a pending found name, with its documents."""
    db = master.connection
    if found is None:  # (another drawing may have added it meanwhile: then that one is it)
        db.execute(
            "INSERT OR IGNORE INTO found_names (name, normalized, source, created_at) "
            "VALUES (?, ?, 'author', ?)",
            (name, fold(name), _now()),
        )
        found = int(db.execute(
            "SELECT id FROM found_names WHERE source = 'author' AND normalized = ?", (fold(name),)
        ).fetchone()[0])  # fmt: skip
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
    """Give every author with documents an identity, or let it wait (see the module text)."""
    from caixa.documents.people import match

    db = master.connection
    organized = _organized_authors(master)
    authors = db.execute(
        "SELECT a.id, a.name FROM authors a WHERE a.person_id IS NULL "
        "AND EXISTS (SELECT 1 FROM documents d WHERE d.author_id = a.id) ORDER BY a.id"
    ).fetchall()
    for author_id, name in authors:
        name = str(name)
        found = _found(master, name)
        if found is not None and found[1] == "tag":
            continue
        person: Optional[int] = None
        if found is not None and found[1] == "matched" and found[2] is not None:
            person = int(found[2])
        if person is None:
            person = match(master, name)
        if person is None and fold(name) in organized:
            person = _new_identity(master, name, "business")
        if person is None:
            _wait(master, int(author_id), name, found[0] if found else None)
            continue
        db.execute("UPDATE authors SET person_id = ? WHERE id = ?", (person, author_id))
        if found is not None and found[1] != "matched":
            db.execute(
                "UPDATE found_names SET status = 'matched', person_id = ?, decided_at = ? "
                "WHERE id = ?",
                (person, _now(), found[0]),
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


__all__ = ["follow", "match", "sync_authors"]
