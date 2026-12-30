"""Notes in the master database (Istanbul/Obsidian, D3; R10).

Each note is an item (`obsidian:note:<id>`), so the box's totals, its timeline and its search count and find it as they do
messages. Its id is made once, from its vault and its first path, and stays with it when it is moved.

`save` is given all notes of a vault as they are to be, and makes the database so: what is new comes in, what changed is
written, what is not among them goes, and the rest is left alone. Where each link leads is worked out over the whole vault, since
a new note can make an old link work. Each note that is new, changed, linked anew or gone has one line in the change log."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any, NamedTuple, Optional, Sequence
from urllib.parse import quote

from caixa.box import Box
from caixa.identities import fold
from caixa.master import Master

from . import FOLDER
from .dates import USUAL, When
from .links import Places, address, folded, is_file, last

if TYPE_CHECKING:
    from .reading import Link, Note

COLLECTOR, SERVICE, KIND = "obsidian", "Obsidian", "note"


@dataclass(frozen=True)
class VaultRow:
    id: int
    name: str
    kind: str  # `folder` or `repository`
    source: str  # the folder it came from
    branch: Optional[str] = None
    source_commit: Optional[str] = None  # the last commit taken in, by its number in the vault
    commit: Optional[str] = None  # and in the box
    strict: bool = False
    daily: str = USUAL
    updated_at: str = ""


@dataclass(frozen=True)
class Kept:
    """A note as it is to be in the box. `id`: the item it is, when the box has it."""

    note: Note
    sha256: str
    written: When
    by: str  # what says when it was written: `property`, `name`, `commit` or `file`
    changed: Optional[datetime] = None
    versions: int = 0
    gone: Optional[str] = None  # since when it is no longer in the vault
    id: Optional[str] = None


@dataclass(frozen=True)
class Known:
    """A note as the box has it."""

    id: str
    path: str
    sha256: str
    written: When
    by: str
    changed: Optional[datetime]
    versions: int
    gone: Optional[str]


@dataclass
class Stored:
    inserted: int = 0
    updated: int = 0
    linked: int = 0
    deleted: int = 0
    unchanged: int = 0
    logged: set[str] = field(default_factory=set)  # the items that have a line in the change log
    ids: dict[str, str] = field(default_factory=dict)  # path → item


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ready(db: sqlite3.Connection) -> bool:
    """Whether a box has the tables: one of an older version that is only read may not."""
    return db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'notes'").fetchone() is not None


# --- vaults ---


def vaults(master: Master) -> list[VaultRow]:
    if not ready(master.connection):
        return []
    rows = master.connection.execute(
        "SELECT id, name, kind, source, branch, source_commit, box_commit, strict, daily, updated_at FROM note_vaults"
    )
    found = [
        VaultRow(
            id=int(row[0]), name=str(row[1]), kind=str(row[2]), source=str(row[3]), branch=row[4], source_commit=row[5], commit=row[6],
            strict=bool(row[7]), daily=str(row[8]), updated_at=str(row[9]),
        )  # fmt: skip
        for row in rows
    ]
    return sorted(found, key=lambda one: folded(one.name))


def counts(master: Master) -> dict[str, int]:
    """How many notes each vault has."""
    if not ready(master.connection):
        return {}
    rows = master.connection.execute(
        "SELECT v.name, COUNT(n.item_id) FROM note_vaults v LEFT JOIN notes n ON n.vault_id = v.id GROUP BY v.id ORDER BY v.name"
    )
    return {str(name): int(many) for name, many in rows}


# (the day of a note, where it is said and is not only that of its file)
_DAY = "strftime('%Y-%m-%d', i.timestamp_utc, COALESCE(i.tz_offset_minutes, 0) || ' minutes')"


# (and as much of it as is known)
_KNOWN = f"SUBSTR({_DAY}, 1, CASE i.time_precision WHEN 'year' THEN 4 WHEN 'month' THEN 7 ELSE 10 END)"


def days(master: Master) -> dict[str, int]:
    """How many notes were written on each day, for those that say when."""
    rows = master.connection.execute(
        f"SELECT {_DAY}, COUNT(*) FROM notes n JOIN items i ON i.id = n.item_id WHERE n.written_by != 'file' GROUP BY 1 ORDER BY 1"
    )
    return {str(day): int(many) for day, many in rows if day}


def size(master: Master) -> int:
    """How long all notes are, in bytes."""
    said = master.connection.execute("SELECT SUM(LENGTH(CAST(i.text AS BLOB))) FROM notes n JOIN items i ON i.id = n.item_id")
    return int(said.fetchone()[0] or 0)


class Titled(NamedTuple):
    """What a note is found by."""

    vault: str
    path: str
    title: str
    aliases: str  # as JSON
    day: str  # when it was written, or as much as is known of it
    gone: bool


#: What `titled` reads, and from where.
TITLED = (
    f"v.name, n.path, n.title, n.aliases, CASE WHEN n.written_by = 'file' THEN '' ELSE {_KNOWN} END, n.gone_at IS NOT NULL "
    "FROM notes n JOIN items i ON i.id = n.item_id JOIN note_vaults v ON v.id = n.vault_id"
)
#: What is said of a note that is no longer in its vault.
DELETED = "deleted in the vault"


def titled(row: Sequence[Any]) -> Titled:
    vault, path, title, aliases, day, gone = row
    return Titled(str(vault), str(path), str(title), str(aliases), str(day or ""), bool(gone))


def titles(master: Master) -> list[Titled]:
    """All notes of all vaults."""
    return [titled(row) for row in master.connection.execute(f"SELECT {TITLED} ORDER BY v.name, n.path")]


def titles_of(master: Master, items: Sequence[str]) -> dict[str, str]:
    """The titles of these notes."""
    rows = master.connection.execute(
        f"SELECT item_id, title FROM notes WHERE item_id IN ({', '.join('?' * len(items))})", tuple(items)
    )
    return {str(item): str(title) for item, title in rows}


def add_vault(master: Master, name: str, kind: str, source: str, import_id: Optional[int] = None) -> VaultRow:
    now = _now()
    cursor = master.connection.execute(
        "INSERT INTO note_vaults (name, kind, source, daily, first_import_id, last_import_id, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (name, kind, source, USUAL, import_id, import_id, now),
    )
    return VaultRow(int(cursor.lastrowid or 0), name, kind, source, updated_at=now)


def update_vault(master: Master, vault: VaultRow, import_id: Optional[int] = None) -> VaultRow:
    now = _now()
    master.connection.execute(
        "UPDATE note_vaults SET kind = ?, source = ?, branch = ?, source_commit = ?, box_commit = ?, strict = ?, daily = ?, updated_at = ?, "
        "last_import_id = COALESCE(?, last_import_id) WHERE id = ?",
        (
            vault.kind,
            vault.source,
            vault.branch,
            vault.source_commit,
            vault.commit,
            int(vault.strict),
            vault.daily,
            now,
            import_id,
            vault.id,
        ),
    )
    return replace(vault, updated_at=now)


def remove_vault(master: Master, vault: VaultRow, import_id: Optional[int] = None) -> int:
    """Take a vault and its notes out of the database; how many notes there were."""
    gone = save(master, vault, [], import_id).deleted
    master.connection.execute("DELETE FROM note_vaults WHERE id = ?", (vault.id,))
    return gone


# --- notes ---


def known(master: Master, vault: VaultRow) -> dict[str, Known]:
    """The notes that the box has of a vault, by their paths."""
    rows = master.connection.execute(
        "SELECT n.item_id, n.path, n.sha256, i.timestamp_utc, i.tz_offset_minutes, i.time_precision, n.written_by, n.changed_at, n.versions, "
        "n.gone_at FROM notes n JOIN items i ON i.id = n.item_id WHERE n.vault_id = ? ORDER BY n.path",
        (vault.id,),
    )
    found = {}
    for item, path, sha256, moment, offset, precision, by, changed, versions, gone in rows:
        written = When(datetime.fromisoformat(moment).astimezone(timezone(timedelta(minutes=offset or 0))), str(precision))
        when = datetime.fromisoformat(changed).astimezone() if changed else None
        found[str(path)] = Known(str(item), str(path), str(sha256), written, str(by), when, int(versions), gone)
    return found


def page(vault: str, path: str = "") -> str:
    """The end of the reader's address for a note, or for a vault."""
    note = f"&note={quote(address(path), safe='/')}" if path else ""
    return f"#vault={quote(vault, safe='')}{note}"


def _identity(db: sqlite3.Connection, vault: str, path: str, taken: set[str]) -> str:
    """An id for a new note. Another note can have been in its place before, and was moved since: it keeps the id."""
    number = 0
    while True:
        said = f"{vault}\0{path}" + (f"\0{number}" if number else "")
        made = f"{COLLECTOR}:{KIND}:{hashlib.sha256(said.encode('utf-8', 'surrogatepass')).hexdigest()[:16]}"
        if made not in taken and db.execute("SELECT 1 FROM items WHERE id = ?", (made,)).fetchone() is None:
            return made
        number += 1


def save(master: Master, vault: VaultRow, notes: Sequence[Kept], import_id: Optional[int]) -> Stored:
    """Make the vault's notes in the database those that are given."""
    db, stored = master.connection, Stored()
    known = {
        str(row[0]): row
        for row in db.execute(
            "SELECT n.item_id, n.path, n.gone_at, i.content_hash, i.version FROM notes n JOIN items i ON i.id = n.item_id WHERE n.vault_id = ?",
            (vault.id,),
        )
    }
    links, tags = _rows(db, "note_links", vault), _rows(db, "note_tags", vault)  # (before any goes: a link loses its end then)
    whose = [one.id if one.id in known else None for one in notes]
    stored.deleted = master.delete_items(sorted(gone := set(known) - set(whose)), import_id)
    stored.logged |= gone
    taken = {one for one in whose if one} | gone  # (a new note does not become the one that went)
    ids: list[str] = []
    for one, item in zip(notes, whose):
        ids.append(item or _identity(db, vault.name, one.note.path, taken))
        taken.add(ids[-1])
        stored.ids[one.note.path] = ids[-1]
    for one, item in zip(notes, ids):  # (two that change names with each other: neither may stand in the other's way)
        if item in known and known[item][1] != one.note.path:
            db.execute("UPDATE notes SET path = ? WHERE item_id = ?", (f"\0{item}", item))
    changed: set[str] = set()
    for one, item in zip(notes, ids):
        row = known.get(item)
        if row is not None and one.gone and row[2]:
            one = replace(one, gone=str(row[2]))
        values = _item(vault, one)
        if row is None:
            db.execute(
                f"INSERT INTO items (id, type, collector, service, {', '.join(values)}, first_import_id, last_import_id) "
                f"VALUES (?, ?, ?, ?, {', '.join('?' * len(values))}, ?, ?)",
                (item, KIND, COLLECTOR, SERVICE, *values.values(), import_id, import_id),
            )
        elif row[3] != values["content_hash"]:
            db.execute(
                f"UPDATE items SET {', '.join(f'{name} = ?' for name in values)}, version = version + 1, "
                "last_import_id = COALESCE(?, last_import_id) WHERE id = ?",
                (*values.values(), import_id, item),
            )
        else:
            _note(db, vault, item, one, new=False)  # (how often it changed is no change of its own)
            continue
        _note(db, vault, item, one, new=row is None)
        changed.add(item)
        master.log_change(item, "insert" if row is None else "update", 1 if row is None else int(row[4]) + 1, import_id)
        if row is None:
            stored.inserted += 1
        else:
            stored.updated += 1
    stored.logged |= changed
    for item in _connect(db, notes, ids, changed, links, tags):
        master.log_change(item, "link", int(known[item][4]), import_id)
        stored.linked += 1
        stored.logged.add(item)
    stored.unchanged = len(notes) - stored.inserted - stored.updated - stored.linked
    return stored


def _item(vault: VaultRow, one: Kept) -> dict[str, Any]:
    moment = one.written.moment
    offset = moment.utcoffset()
    values: dict[str, Any] = {
        "conversation": vault.name,
        "timestamp_utc": moment.astimezone(timezone.utc).isoformat(),
        "tz_offset_minutes": int(offset.total_seconds() // 60) if offset is not None else 0,
        "time_precision": one.written.precision,
        "text": _text(one.note.text),
        "file_path": f"{FOLDER}/index.html",
        "anchor": page(vault.name, one.note.path),
    }
    said = json.dumps([*values.values(), one.sha256, one.by, one.gone is not None], ensure_ascii=True)
    return {**values, "content_hash": hashlib.sha256(said.encode()).hexdigest()}


def _text(said: str) -> str:
    """Text as the database can hold it: half a character, from a name that is no text, becomes a question mark."""
    return said.encode("utf-8", "replace").decode("utf-8")


def _note(db: sqlite3.Connection, vault: VaultRow, item: str, one: Kept, new: bool) -> None:
    note = one.note
    changed = one.changed.astimezone(timezone.utc).isoformat() if one.changed else None
    if not new:
        same = db.execute("SELECT path, changed_at, versions, sha256, gone_at FROM notes WHERE item_id = ?", (item,)).fetchone()
        if same is not None and tuple(same) == (_text(note.path), changed, one.versions, one.sha256, one.gone):
            return
    said = json.dumps(note.properties, ensure_ascii=False, allow_nan=False)
    aliases = json.dumps(note.aliases, ensure_ascii=False)
    db.execute(
        "INSERT INTO notes (item_id, vault_id, path, title, aliases, properties, written_by, changed_at, versions, sha256, gone_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (item_id) DO UPDATE SET path = excluded.path, title = excluded.title, "
        "aliases = excluded.aliases, properties = excluded.properties, written_by = excluded.written_by, changed_at = excluded.changed_at, "
        "versions = excluded.versions, sha256 = excluded.sha256, gone_at = excluded.gone_at",
        (
            item,
            vault.id,
            _text(note.path),
            _text(note.title),
            _text(aliases),
            _text(said),
            one.by,
            changed,
            one.versions,
            one.sha256,
            one.gone,
        ),
    )


def _rows(db: sqlite3.Connection, table: str, vault: VaultRow) -> dict[str, list[tuple[Any, ...]]]:
    """The links or the tags of a vault's notes, as they are."""
    rows: dict[str, list[tuple[Any, ...]]] = {}
    for row in db.execute(
        f"SELECT * FROM {table} WHERE item_id IN (SELECT item_id FROM notes WHERE vault_id = ?) ORDER BY item_id, position",
        (vault.id,),
    ):
        rows.setdefault(str(row[0]), []).append(tuple(row))
    return rows


def _connect(
    db: sqlite3.Connection,
    notes: Sequence[Kept],
    ids: Sequence[str],
    changed: set[str],
    links: dict[str, list[tuple[Any, ...]]],
    tags: dict[str, list[tuple[Any, ...]]],
) -> list[str]:
    """Links and tags, where they lead now. Gives the notes that did not change themselves and are linked anew."""
    places = Places(one.note.path for one in notes)
    item_of = dict(zip((one.note.path for one in notes), ids))
    anew = []
    for one, item in zip(notes, ids):
        wanted = [_link(one.note, number, item, places, item_of) for number in range(len(one.note.links))]
        if links.get(item, []) != wanted:
            db.execute("DELETE FROM note_links WHERE item_id = ?", (item,))
            db.executemany("INSERT INTO note_links VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", wanted)
            if item not in changed:
                anew.append(item)
        said = [(item, number, _text(tag), _text(folded(tag)), source) for number, (tag, source) in enumerate(one.note.tags)]
        if tags.get(item, []) != said:
            db.execute("DELETE FROM note_tags WHERE item_id = ?", (item,))
            db.executemany("INSERT INTO note_tags VALUES (?, ?, ?, ?, ?)", said)
    return anew


def leads(note: Note, link: Link, places: Places) -> tuple[Optional[str], bool, Optional[str]]:
    """Where a link of a note leads: the note, if it was written; whether to a file that is no note; and the name of the note, written
    or not, as names are compared, unless it is this one."""
    path = places.find(link.target, note.path)
    file = path is None and is_file(link.target)
    return path, file, None if file or path == note.path else fold(last(path or link.target)) or None


def _link(note: Note, number: int, item: str, places: Places, item_of: dict[str, str]) -> tuple[Any, ...]:
    link = note.links[number]
    path, file, name = leads(note, link, places)
    return (
        item, number, _text(link.target), _text(link.place), item_of[path] if path else None, name and _text(name), int(file), int(link.embed),
        _text(link.shown), _text(link.around), link.property and _text(link.property),
    )  # fmt: skip


def vaults_of(box: Box) -> dict[str, VaultRow]:
    """The vaults of a box, by their names."""
    if not box.master_path.exists():
        return {}
    with box.master(read_only=True) as master:
        return {one.name: one for one in vaults(master)}
