"""Whom the notes link to (Istanbul/Obsidian, D33, D34).

A link counts for an identity when the name of the note it leads to is exactly theirs: their name, or one of their other names,
capitals and accents aside. It counts in the text and in the properties, and whether the note was ever written or not. A name that
two identities share is neither's, unless it is the name of one of them. Telephone numbers, addresses and user names are no names.

Nothing is asked, and no identity is made of a note, nor kept by one that an import made by itself.

`link` works from the links that the database keeps, so a change to an identity needs no file. It keeps in `item_people` whom each
note links to (`mentioned`), and whose name a note has (`named`). `on_pages` is what the pages of identities show of that, and
`write` tells the reader where they are, for the way back.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Iterable, NamedTuple, Optional
from urllib.parse import quote

from caixa.box import Box
from caixa.identities import fold, media
from caixa.master import Master

from . import FOLDER, reader, store, there
from .links import Places, last

if TYPE_CHECKING:
    from .reading import Note

_NOTES = media.Medium(store.COLLECTOR, "notes", fold)
MENTIONED, NAMED = "mentioned", "named"


def _whose(master: Master, names: Iterable[str]) -> dict[str, int]:
    """Those of these names that are an identity's."""
    known, found = media.Known(master, _NOTES), {}
    for name in set(names):
        key = fold(name)
        people = known.names.get(key) or known.others.get(key) or ()
        if len(people) == 1:
            [found[name]] = people
    return found


def _linked(master: Master) -> list[tuple[str, str]]:
    """Each note, and the names of the notes that it links to."""
    return [
        (str(item), str(name))
        for item, name in master.connection.execute("SELECT DISTINCT item_id, name FROM note_links WHERE name IS NOT NULL")
    ]


def link(master: Master) -> None:
    """Bring whom the notes are about up to date with the identities as they are."""
    if not store.ready(master.connection):
        return
    db = master.connection
    titles = [(str(item), str(title)) for item, title in db.execute("SELECT item_id, title FROM notes")]
    linked = _linked(master)
    whose = _whose(master, (name for _item, name in [*titles, *linked]))
    wanted = {(item, whose[name], MENTIONED) for item, name in linked if name in whose}
    own = {(item, whose[title]) for item, title in titles if title in whose}
    wanted = {one for one in wanted if one[:2] not in own} | {(*one, NAMED) for one in own}
    have = {
        (str(item), int(person), str(role))
        for item, person, role in db.execute(
            "SELECT ip.item_id, ip.person_id, ip.role FROM item_people ip JOIN notes n ON n.item_id = ip.item_id"
        )
    }
    db.executemany("DELETE FROM item_people WHERE item_id = ? AND person_id = ? AND role = ?", sorted(have - wanted))
    db.executemany("INSERT INTO item_people (item_id, person_id, role) VALUES (?, ?, ?)", sorted(wanted - have))


def link_notes(box: Box) -> None:
    if there(box):
        with box.master() as master:
            link(master)
            master.commit()


class About(NamedTuple):
    """A note about someone."""

    person: str
    own: bool  # it has their name
    note: store.Titled


def shown(master: Master) -> list[About]:
    """What the pages of identities say of the notes: of each identity, the note with their own name, and then the newest first."""
    if not store.ready(master.connection):
        return []
    rows = master.connection.execute(
        f"SELECT p.name, ip.role = '{NAMED}', {store.TITLED} JOIN item_people ip ON ip.item_id = n.item_id "
        "JOIN people p ON p.id = ip.person_id"
    )
    found = [About(str(row[0]), bool(row[1]), store.titled(row[2:])) for row in rows]
    found.sort(key=lambda one: (one.note.vault, one.note.path))
    found.sort(key=lambda one: one.note.day, reverse=True)  # (those without a day come last)
    return sorted(found, key=lambda one: (one.person, not one.own))


def on_pages(box: Box) -> dict[str, list[dict[str, Any]]]:
    """`{an identity's name: the notes about them}`, as a group of links of their page (`chattr.pages._page_links`)."""
    if not there(box):
        return {}
    with box.master(read_only=True) as master:
        about = shown(master)
    found: dict[str, list[dict[str, Any]]] = {}
    for one in about:
        note = one.note
        [group] = found.setdefault(
            one.person, [{"group": FOLDER, "source": store.SERVICE, "linked": "Notes about them", "links": []}]
        )
        known = "" if len(note.day) == 10 else note.day  # (a page puts a month's note on its first day)
        where = (note.vault, note.path.rpartition("/")[0], known, store.DELETED if note.gone else "")
        group["links"].append(
            {
                "label": note.title,
                "href": f"{FOLDER}/index.html{store.page(note.vault, note.path)}",
                "note": " · ".join(filter(None, where)),
                "date": note.day,
                "first": f"Their own note in {note.vault}" if one.own else "",
            }
        )
    return found


def named(box: Optional[Box], notes: Iterable[Note]) -> list[str]:
    """The identities that these notes of a vault are about, for its preview."""
    if box is None or not box.master_path.exists():
        return []
    notes = list(notes)
    places = Places(note.path for note in notes)
    names = {name for note in notes for one in note.links if (name := store.leads(note, one, places)[2])}
    with box.master(read_only=True) as master:
        whose = _whose(master, names | {note.title for note in notes})
        called = {person.id: person.name for person in master.people()}
    return sorted({called[person] for person in whose.values()}, key=fold)


def write(box: Box) -> None:
    """Tell the reader which names are an identity's that has a page, and where it is: for the note that has the name, and for
    links to one that was never written."""
    from caixa.documents.pages import person_page

    if not there(box):
        return
    with box.master(read_only=True) as master:
        if not store.ready(master.connection):
            return
        named = {(int(vault), str(title)) for vault, title in master.connection.execute("SELECT vault_id, title FROM notes")}
        named |= {
            (int(vault), last(str(target)))
            for vault, target in master.connection.execute(
                "SELECT DISTINCT n.vault_id, l.target FROM note_links l JOIN notes n ON n.item_id = l.item_id "
                "WHERE l.to_item_id IS NULL AND l.name IS NOT NULL"
            )
        }
        whose = _whose(master, (name for _vault, name in named))
        called = {person.id: person.name for person in master.people()}
    pages = {
        person: f"../{quote(page, safe='/()')}"
        for person in set(whose.values())
        if (box.root / (page := person_page(called[person]))).is_file()
    }
    said: dict[str, dict[str, list[str]]] = {}
    for vault, name in sorted(named):
        if name in whose and whose[name] in pages:
            said.setdefault(f"v{vault}", {})[name] = [called[whose[name]], pages[whose[name]]]
    reader.write_people(box.root / FOLDER, said)


def follow(box: Box) -> None:
    """Someone in the box was made, renamed, merged or removed, or their page was drawn."""
    link_notes(box)
    write(box)


__all__ = ["About", "follow", "link", "link_notes", "named", "on_pages", "shown", "write"]
