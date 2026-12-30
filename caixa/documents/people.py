"""Documents and the box's people: who wrote a document, and who it names.

A name matches a person of the box by their name or one of their `name` aliases, compared with
case, spacing and accents aside (`match`); a name that would match two people matches neither.

`link_documents` records, in `item_people`, every document's author that is a person of the box
as `author`, and every person the model found named in it (its `person` fields) as `mentioned`.
The owner is linked as the author of the documents they wrote (a document they only name is not
linked to them: they are named in everything). `mentioned` links are made only when the setting
`documents.mentions` is on (it is off: a name the model found written in a document is often not who
it is about); an identity the owner's tags name is linked as `named` either way. Only those roles of a
document are kept up to date here; any other is left as it is. It runs before the document pages
are drawn, so an import, a reading, a correction or a renamed author keeps the links current; when
they change and the box has person pages, a change waits for **Update the pages**.

`person_links` is what Chattr's person pages show of documents (its generic `page_links` slot):
each linked person's documents, newest first, each with **Open**; then the posts they are tagged in, and
their photos, their videos and the notes about them (`on_pages`).
"""

from __future__ import annotations

import unicodedata
from collections import defaultdict
from typing import Any, Mapping, Optional

from caixa.box import Box
from caixa.master import Master
from caixa.photos import people as people_in_photos

#: The roles a document's people are linked by (see the module text).
ROLES = ("author", "mentioned", "named")
_ROLE_MARKS = ", ".join("?" for _ in ROLES)


def _fold(name: str) -> str:
    decomposed = unicodedata.normalize("NFKD", name or "")
    bare = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(bare.casefold().split())


def _names(master: Master) -> dict[str, Optional[int]]:
    """Every name a person of the box is known by, folded, to their id (None when two share it)."""
    found: dict[str, Optional[int]] = {}

    def add(name: str, person: int) -> None:
        key = _fold(name)
        if not key:
            return
        found[key] = person if found.get(key, person) == person else None

    db = master.connection
    for person, name in db.execute("SELECT id, name FROM people"):
        add(str(name), int(person))
    for person, value in db.execute("SELECT person_id, value FROM aliases WHERE kind = 'name'"):
        add(str(value), int(person))
    return found


def match(
    master: Master, name: str, names: Optional[Mapping[str, Optional[int]]] = None
) -> Optional[int]:
    """The person of the box this name is, or None (see the module text)."""
    lookup = _names(master) if names is None else names
    return lookup.get(_fold(name))


def _wanted(
    master: Master, named: dict[str, set[int]], mentions: bool = False
) -> dict[str, set[tuple[int, str]]]:
    names = _names(master)
    owner = master.owner_id()
    db = master.connection
    wanted: dict[str, set[tuple[int, str]]] = {
        str(item): set() for (item,) in db.execute("SELECT item_id FROM documents")
    }
    for item, author, identity in db.execute(
        "SELECT d.item_id, a.name, a.person_id FROM documents d JOIN authors a ON a.id = d.author_id"
    ):  # the author's identity first (`caixa.identities.authors`), else a person of that name
        person = int(identity) if identity is not None else names.get(_fold(str(author)))
        if person is not None:
            wanted[str(item)].add((person, "author"))  # (the owner too: documents they wrote)
    for item, value in db.execute(
        "SELECT DISTINCT item_id, value FROM document_fields "
        "WHERE field = 'person' AND state != 'rejected' AND value IS NOT NULL AND ?",
        (1 if mentions else 0,),
    ):
        person = names.get(_fold(str(value)))
        if person is None or person == owner or str(item) not in wanted:
            continue
        if (person, "author") not in wanted[str(item)]:
            wanted[str(item)].add((person, "mentioned"))
    for item, people in named.items():  # the identities the owner's tags name
        if item in wanted:
            wanted[item] |= {(person, "named") for person in people}
    return wanted


def _has_person_pages(box: Box) -> bool:
    return (box.work_dir("chattr") / "Database" / "chattr.sqlite").is_file()


def link_documents(box: Box, announce: bool = True) -> set[int]:
    """Bring every document's `author` and `mentioned` links up to date (see the module text);
    returns the people whose links changed. A change waits for Update the pages unless `announce`
    is False (the pages are being drawn by the caller)."""
    from caixa.identities.authors import sync_authors
    from caixa.identities.tags import sync_tags

    changed: set[int] = set()
    with box.master() as master:
        sync_authors(master)  # every author an identity, or a name waiting for one
        named = sync_tags(master)  # the identities the owner's tags name
        db = master.connection
        have: dict[str, set[tuple[int, str]]] = defaultdict(set)
        for item, person, role in db.execute(
            "SELECT ip.item_id, ip.person_id, ip.role FROM item_people ip "
            f"JOIN documents d ON d.item_id = ip.item_id WHERE ip.role IN ({_ROLE_MARKS})",
            ROLES,
        ):
            have[str(item)].add((int(person), str(role)))
        from caixa import settings as box_settings

        mentions = bool(box_settings.load(box).get("documents.mentions"))
        for item, links in _wanted(master, named, mentions).items():
            for person, role in have.get(item, set()) - links:
                db.execute(
                    "DELETE FROM item_people WHERE item_id = ? AND person_id = ? AND role = ?",
                    (item, person, role),
                )
                changed.add(person)
            for person, role in links - have.get(item, set()):
                db.execute(
                    "INSERT OR IGNORE INTO item_people (item_id, person_id, role) VALUES (?, ?, ?)",
                    (item, person, role),
                )
                changed.add(person)
    if changed and announce and _has_person_pages(box):
        box.add_pending("pages")
    return changed


def _day(text: str, last: bool) -> str:
    """A document's date (YYYY-MM-DD, YYYY-MM or YYYY) as a day: its first, or its last."""
    parts = text.split("-")
    if len(parts) >= 3:
        return text
    if len(parts) == 2:
        return f"{text}-28" if last else f"{text}-01"
    return f"{text}-12-31" if last else f"{text}-01-01"


def _links(box: Box) -> dict[str, list[dict[str, Any]]]:
    """Every identity's documents, and every PDF name nobody has matched yet with the documents it
    came from: `{name: [{label, href, note, date}]}`, newest first. Everything drawn about
    documents and identities (a page's entries, a tile's count) is made from this one list."""
    if not box.master_path.exists():
        return {}
    with box.master(read_only=True) as master:
        try:
            rows = master.connection.execute(
                "SELECT p.name, ip.role, d.title, d.date, d.original_filename, i.file_path "
                "FROM item_people ip JOIN people p ON p.id = ip.person_id "
                "JOIN documents d ON d.item_id = ip.item_id JOIN items i ON i.id = d.item_id "
                f"WHERE ip.role IN ({_ROLE_MARKS}) AND (p.is_owner = 0 OR ip.role = 'author') "
                "ORDER BY p.name, d.date IS NULL, d.date DESC, d.title",
                ROLES,
            ).fetchall()
            rows += master.connection.execute(
                "SELECT f.name, 'author', d.title, d.date, d.original_filename, i.file_path "
                "FROM found_names f JOIN found_name_items fi ON fi.found_name_id = f.id "
                "JOIN documents d ON d.item_id = fi.item_id JOIN items i ON i.id = d.item_id "
                "WHERE f.source = 'author' AND f.status = 'pending' "
                "ORDER BY f.name, d.date IS NULL, d.date DESC, d.title"
            ).fetchall()
        except Exception:  # an older database, before documents
            return {}
    found: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for name, role, title, date, original, path in rows:
        label = " ".join(filter(None, [f"({date})" if date else "", title or original]))
        note = "by them" if role == "author" else "names them"
        found[str(name)].append({"label": label, "href": str(path), "note": note, "date": str(date or "")})
    return found


def on_pages(box: Box) -> dict[str, list[dict[str, Any]]]:
    """`{an identity's name: the photos (Phase1-QfotoIntegration, D14) and the videos (QVideo, D35) they are in, and the notes about
    them (Obsidian, D34)}`, as groups of links."""
    from caixa.obsidian import people as people_in_notes
    from caixa.video import people as people_in_videos

    found = {name: [group] for name, group in people_in_photos.on_pages(box).items()}
    for others in (people_in_videos.on_pages(box), people_in_notes.on_pages(box)):
        for name, groups in others.items():
            found.setdefault(name, []).extend(groups)
    return found


def person_links(box: Box) -> dict[str, list[dict[str, Any]]]:
    """For Chattr's person pages: `{person's name: [{group: "Documents", links: [{label, href,
    note}]}]}`, hrefs relative to the box, newest first. A PDF name nobody has matched yet has a
    page too, with the documents it came from."""
    from caixa.social.people import person_links as social_links

    found: dict[str, list[dict[str, Any]]] = {name: [{"group": "Documents", "links": links}] for name, links in _links(box).items()}
    for name, groups in social_links(box).items():  # the posts they are tagged in (Social, D17)
        found.setdefault(name, []).extend(groups)
    for name, groups in on_pages(box).items():
        found.setdefault(name, []).extend(groups)
    return found


def identity_documents(box: Box, seen: Optional[dict[str, list[dict[str, Any]]]] = None) -> dict[str, dict[str, Any]]:
    """What a tile says of an identity's documents, photos, videos and notes: `{name: {items, first, last, sources}}`
    (days; the items of each source), counted from the same lists as the page's entries, so the tile and
    the page agree. `seen` is who is in the photos and videos (`on_pages`), when it is known already."""
    said: dict[str, dict[str, Any]] = {}
    shown: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(dict)
    for name, links in _links(box).items():
        shown[name]["PDF"] = links
    for name, groups in (on_pages(box) if seen is None else seen).items():
        for group in groups:
            shown[name].setdefault(group["source"], []).extend(group["links"])
    for name, sources in shown.items():
        dates = [str(link["date"]) for links in sources.values() for link in links if link["date"]]
        counts = {source: sum(link.get("items", 1) for link in links) for source, links in sources.items()}
        said[name] = {
            "items": sum(counts.values()),
            "first": min((_day(d, False) for d in dates), default=""),
            "last": max((_day(d, True) for d in dates), default=""),
            "sources": counts,
        }
    return said


def extra_people(box: Box, seen: Optional[dict[str, list[dict[str, Any]]]] = None) -> list[dict[str, Any]]:
    """The identities Chattr's conversations do not show, for its index (`extra_people`): each
    identity with a document, a photo, a video or a note (`seen`: `on_pages`, when it is known already), and each PDF
    name nobody has matched yet, which carries the name as a handle (service `PDF`) so the index names,
    merges or removes it as it does any other handle."""
    if not box.master_path.exists():
        return []
    with box.master(read_only=True) as master:
        try:
            pending = {
                str(r[0])
                for r in master.connection.execute(
                    "SELECT name FROM found_names WHERE source = 'author' AND status = 'pending'"
                )
            }
            people = {
                str(r[0]) for r in master.connection.execute("SELECT name FROM people")
            }
        except Exception:
            return []
    told: list[dict[str, Any]] = []
    for name in sorted({*_links(box), *(on_pages(box) if seen is None else seen)}, key=str.casefold):
        if name in pending and name not in people:
            told.append({"title": name, "handles": [{"service": "PDF", "identifier": name}]})
        else:
            told.append({"title": name})
    return told


__all__ = ["ROLES", "extra_people", "identity_documents", "link_documents", "match", "person_links"]
