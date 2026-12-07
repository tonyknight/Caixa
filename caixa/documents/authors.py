"""The authors documents are filed under: listed, renamed and merged, their folders following.

An author's name is its folder in each year (`Documents/PDF/<YYYY>/<Author>/`) and the end of its
documents' archival names. Renaming an author moves and renames every file of theirs, and keeps
the old name as an alias, so the filenames, properties and text that say it still find them.
Merging two authors (one organization written two ways) gives the documents, and the aliases, to
the one kept. Each move is returned, so undo can put the files back.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Optional

from caixa.documents import author_knowledge, records
from caixa.documents.archive import Facts, place
from caixa.documents.reconcile import _move


def list_authors(master: Any) -> list[dict[str, Any]]:
    """Every author with its aliases and how many documents it has, by name."""
    db = master.connection
    found = []
    for row in db.execute("SELECT * FROM authors ORDER BY name COLLATE NOCASE"):
        aliases = [
            str(r[0])
            for r in db.execute(
                "SELECT alias FROM author_aliases WHERE author_id = ? AND alias != ? ORDER BY alias",
                (row["id"], row["name"]),
            )
        ]
        (count,) = db.execute(
            "SELECT COUNT(*) FROM documents WHERE author_id = ?", (row["id"],)
        ).fetchone()
        found.append(
            {
                "id": row["id"],
                "name": row["name"],
                "kind": row["kind"],
                "person_id": row["person_id"],
                "aliases": aliases,
                "documents": int(count),
            }
        )
    return found


def _organized_name(master: Any, item_id: str, current: str, author: str) -> Optional[str]:
    """The owner's organized name for a document refiled under `author`: its author's brackets
    rewritten where they are, or the name as it is when it names no author (D30). None for a
    document whose name is Caixa's."""
    from pathlib import PurePosixPath

    from caixa.documents.organized import read_organized, rewrite

    organized = master.connection.execute(
        "SELECT 1 FROM document_fields WHERE item_id = ? AND field = 'organized' LIMIT 1",
        (item_id,),
    ).fetchone()
    name = read_organized(PurePosixPath(current).name) if organized else None
    if name is None:
        return None
    return rewrite(name, author=author) if name.author else name.name


def _refile(box: Any, master: Any, author_id: int) -> list[tuple[str, str]]:
    """File every document of an author again under the author's name as it is now."""
    db = master.connection
    (name,) = db.execute("SELECT name FROM authors WHERE id = ?", (author_id,)).fetchone()
    moves: list[tuple[str, str]] = []
    items = [
        r[0] for r in db.execute("SELECT item_id FROM documents WHERE author_id = ?", (author_id,))
    ]
    for item_id in items:
        record = replace(records.load_record(master, item_id), author=str(name))
        relative = place(
            box, record.original_filename, record.source_sha256,
            Facts(date=record.date, title=record.title, author=record.author),
            record.format, current=record.file_path,
            filename=_organized_name(master, item_id, record.file_path, str(name)),
        )  # fmt: skip
        if relative != record.file_path:
            _move(box, record.file_path, relative)
            moves.append((record.file_path, relative))
        records.save_document(master, replace(record, file_path=relative), None)
    return moves


def rename(box: Any, master: Any, author_id: int, name: str) -> list[tuple[str, str]]:
    """Rename an author (the old name stays an alias); returns the files moved. A name another
    author has is refused (merge them instead)."""
    name = " ".join(name.split())
    if not name:
        raise ValueError("An author needs a name.")
    taken = records.find_author(master, name)
    if taken is not None and taken != author_id:
        raise ValueError(f"'{name}' is another author already; merge the two instead.")
    db = master.connection
    row = db.execute("SELECT name FROM authors WHERE id = ?", (author_id,)).fetchone()
    if row is None:
        raise KeyError(author_id)
    old = str(row[0])
    records.add_author_alias(master, author_id, old)
    db.execute("UPDATE authors SET name = ? WHERE id = ?", (name, author_id))
    records.add_author_alias(master, author_id, name)
    moves = _refile(box, master, author_id)
    owner = next((person.name for person in master.people() if person.is_owner), None)
    known = author_knowledge.load(box)
    author_knowledge.learn_rename(known, old, name, owner)
    author_knowledge.save(box, known)
    return moves


def merge(box: Any, master: Any, source_id: int, target_id: int) -> list[tuple[str, str]]:
    """Give every document and alias of `source_id` to `target_id`, which keeps its name;
    returns the files moved."""
    if source_id == target_id:
        raise ValueError("An author cannot be merged with itself.")
    db = master.connection
    names = {
        int(row[0]): str(row[1])
        for row in db.execute(
            "SELECT id, name FROM authors WHERE id IN (?, ?)", (source_id, target_id)
        )
    }
    for author in (source_id, target_id):
        if db.execute("SELECT 1 FROM authors WHERE id = ?", (author,)).fetchone() is None:
            raise KeyError(author)
    db.execute(
        "UPDATE author_aliases SET author_id = ? WHERE author_id = ?", (target_id, source_id)
    )
    db.execute("UPDATE documents SET author_id = ? WHERE author_id = ?", (target_id, source_id))
    db.execute("DELETE FROM authors WHERE id = ?", (source_id,))
    moves = _refile(box, master, target_id)
    owner = next((person.name for person in master.people() if person.is_owner), None)
    known = author_knowledge.load(box)
    author_knowledge.learn_rename(known, names[source_id], names[target_id], owner)
    author_knowledge.save(box, known)
    return moves


__all__ = ["list_authors", "merge", "rename"]
