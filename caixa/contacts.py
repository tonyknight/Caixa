"""The box's contacts: what the contacts file (.vcf) chosen in Settings says, read once and kept in the box, so that the
file is not needed again.

`.caixa/contacts.sqlite` has the names with their numbers and addresses, and nothing else of a card. It belongs to the box's
settings, so an undo and a reset leave it. Chattr reads vCards: it is given these as a small file in its working folder, as it
is given the box's names (`aliases.json`). While the file chosen is where it was, an import reads a newer version of it.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Iterable, Optional, Sequence

from chattr.people import Contacts

from caixa.box import Box

SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    card INTEGER NOT NULL,
    name TEXT NOT NULL,
    value TEXT               -- a phone number or an email address, as the file has it; NULL for a name alone
);
CREATE TABLE IF NOT EXISTS files (path TEXT NOT NULL, modified INTEGER NOT NULL, size INTEGER NOT NULL);
"""
#: A person's name, and their numbers and addresses.
Card = tuple[str, Sequence[str]]


def chosen(box: Box) -> str:
    """The file chosen in Settings, or ""."""
    from caixa import settings

    return str(settings.load(box).get("contacts.file") or "").strip()


def read(path: str) -> list[Card]:
    """What a contacts file says. Raises ValueError, in words for a person, when it cannot be read."""
    file = Path(path).expanduser()
    try:
        cards: list[Card] = Contacts.cards(file)
        return cards
    except FileNotFoundError:
        raise ValueError(f"there is no file at {path}.") from None
    except OSError as error:
        raise ValueError(f"{path} cannot be read ({error.strerror or error}).") from None


def keep(box: Box, path: str, cards: Iterable[Card]) -> None:
    """Keep what a file says, in place of what was kept before."""
    database = _path(box)
    with closing(sqlite3.connect(database, timeout=30)) as db:
        db.executescript(SCHEMA)
        with db:
            db.execute("DELETE FROM contacts")
            db.execute("DELETE FROM files")
            db.executemany(
                "INSERT INTO contacts (card, name, value) VALUES (?, ?, ?)",
                ((number, name, value) for number, (name, values) in enumerate(cards) for value in (values or (None,))),
            )
            if mark := _mark(path):
                db.execute("INSERT INTO files (path, modified, size) VALUES (?, ?, ?)", (path, *mark))


def forget(box: Box) -> None:
    """No contacts any more."""
    _path(box).unlink(missing_ok=True)


def count(box: Box) -> int:
    """How many people are kept."""
    return len({name for name, _ in _cards(box)})


def follow(box: Box) -> None:
    """Read the file chosen in Settings if it is there and is not the one that was read: a newer version of it, or that of a
    box made by a Caixa that kept no more than its path. One that cannot be read changes nothing."""
    path = chosen(box)
    mark = _mark(path) if path else None
    if mark is None or _was_read(box) == (path, *mark):
        return
    try:
        cards = read(path)
    except ValueError:
        return
    keep(box, path, cards)


def trouble(box: Box) -> Optional[str]:
    """Why a file is chosen and nobody is kept, and what to do; None when all is well."""
    path = chosen(box)
    if not path or _was_read(box) is not None or count(box):
        return None
    try:
        read(path)
        why = f"What {path} says was not kept."
    except ValueError as error:
        why = str(error)
    return (
        f"{why[:1].upper()}{why[1:]} Everyone it named before keeps their name. Choose it again in Settings, under"
        " Contacts, to have it name people in later imports too: Caixa then keeps what it says in the box."
    )


def write(box: Box, target: Path) -> Optional[Path]:
    """The contacts kept, as a vCard file for Chattr; None without any."""
    cards = _cards(box)
    if not cards:
        target.unlink(missing_ok=True)
        return None
    lines: list[str] = []
    for name, values in cards:
        lines += ["BEGIN:VCARD", "VERSION:3.0", f"FN:{_escaped(name)}"]
        lines += [f"{'EMAIL' if '@' in value else 'TEL'}:{_escaped(value)}" for value in values]
        lines.append("END:VCARD")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def _path(box: Box) -> Path:
    return box.caixa_dir / "contacts.sqlite"


def _mark(path: str) -> Optional[tuple[int, int]]:
    """What tells one version of a file from another; None when it is not there."""
    try:
        found = os.stat(Path(path).expanduser())
    except OSError:
        return None
    return found.st_mtime_ns, found.st_size


def _rows(box: Box, query: str) -> list[tuple]:  # type: ignore[type-arg]
    path = _path(box)
    if not path.is_file():
        return []
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=30)) as db:
        return db.execute(query).fetchall()


def _was_read(box: Box) -> Optional[tuple[str, int, int]]:
    rows = _rows(box, "SELECT path, modified, size FROM files")
    return rows[0] if rows else None


def _cards(box: Box) -> list[Card]:
    cards: dict[int, tuple[str, list[str]]] = {}
    for number, name, value in _rows(box, "SELECT card, name, value FROM contacts ORDER BY rowid"):
        _, values = cards.setdefault(number, (name, []))
        if value is not None:
            values.append(value)
    return list(cards.values())


def _escaped(text: str) -> str:
    """As vCard 3.0 writes a value, on its one line."""
    flat = " ".join(text.split())
    return flat.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")


__all__ = ["Card", "chosen", "count", "follow", "forget", "keep", "read", "trouble", "write"]
