"""What Caixa adds to the box's Dashboard (InterfaceUpdates R4, D21).

Chattr draws the Dashboard from the messages and mail it holds. Caixa gives it what only the master
knows: the documents (a source like the others), the names waiting to be matched, the last imports
and how many identities are people or businesses. Every part is small whatever the box holds: counts,
a month-by-month tally, a few names. Nothing here is shown for what the box does not hold.
"""

from __future__ import annotations

from typing import Any

from caixa.box import Box
from caixa.documents.people import extra_people, identity_documents

#: The index's view of the names waiting to be matched (shown only when Caixa serves the page).
NAMES_HREF = "#names"


def _rows(box: Box, sql: str) -> list[Any]:
    if not box.master_path.exists():
        return []
    with box.master(read_only=True) as master:
        try:
            return master.connection.execute(sql).fetchall()
        except Exception:  # an older database, before this table
            return []


def _day(text: str, last: bool) -> str:
    """A document's date (YYYY-MM-DD, YYYY-MM or YYYY) as a day: its first, or its last."""
    parts = text.split("-")
    if len(parts) == 3:
        return text
    if len(parts) == 2:
        return f"{text}-28" if last else f"{text}-01"
    return f"{text}-12-31" if last else f"{text}-01-01"


def documents(box: Box) -> dict[str, Any] | None:
    """The PDF documents as a source: items, bytes, months, the names found in them. None when
    the box holds none."""
    rows = _rows(box, "SELECT COALESCE(date, ''), size FROM documents WHERE format = 'pdf'")
    if not rows:
        return None
    months: dict[str, int] = {}
    dated: list[str] = []
    for date, _size in rows:
        date = str(date)
        if len(date) >= 4 and date[:4].isdigit():
            months[date[:7] if len(date) >= 7 else f"{date[:4]}-01"] = (
                months.get(date[:7] if len(date) >= 7 else f"{date[:4]}-01", 0) + 1
            )
            dated.append(date)
    known = int(
        (_rows(box, "SELECT COUNT(DISTINCT author_id) FROM documents WHERE format = 'pdf' "
                    "AND author_id IS NOT NULL") or [[0]])[0][0]
    )  # fmt: skip
    return {
        "name": "PDF",  # (a source is named by what it is; a later format gets its own)
        "items": len(rows),
        "files": len(rows),
        "bytes": sum(int(size or 0) for _, size in rows),
        "months": months,
        "first": _day(min(dated), False) if dated else "",
        "last": _day(max(dated), True) if dated else "",
        "line": "PDF" + (f" · {known:,} name{'' if known == 1 else 's'}" if known else ""),
    }


def kinds(box: Box) -> str:
    """"3,402 identities · 1,610 in Business": Business is a category (D25), so it is counted as one."""
    found = _rows(
        box,
        "SELECT COUNT(*), SUM(CASE WHEN category = 'business' THEN 1 ELSE 0 END) "
        "FROM people WHERE is_owner = 0",
    )
    total, business = (int(found[0][0] or 0), int(found[0][1] or 0)) if found else (0, 0)
    if not total:
        return ""
    return f"{total:,} {'identity' if total == 1 else 'identities'}" + (
        f" · {business:,} in Business" if business else ""
    )


def identity_aliases(box: Box) -> dict[str, list[str]]:
    """{name: [the other names, numbers and addresses it is known by]}: what the index's filter
    also looks in."""
    found: dict[str, list[str]] = {}
    for name, value in _rows(
        box,
        "SELECT p.name, a.value FROM aliases a JOIN people p ON p.id = a.person_id "
        "WHERE p.is_owner = 0 ORDER BY p.name, a.id",
    ):
        if str(value) != str(name):
            found.setdefault(str(name), []).append(str(value))
    return found


def names_waiting(box: Box) -> int:
    """How many found names wait for the owner to match them: the one number the index shows in
    its sidebar, in the Names to match view's tabs and under Needs you."""
    waiting = _rows(box, "SELECT COUNT(*) FROM found_names WHERE status = 'pending' "
                         "AND source NOT IN ('friend', 'follower')")  # (they wait in Friends and Followers)
    from caixa.identities.names import close_in_media

    if not waiting:
        return 0
    with box.master(read_only=True) as master:
        return int(waiting[0][0]) + len(close_in_media(master))


def needs(box: Box) -> list[dict[str, Any]]:
    """What waits for the owner that only the master knows (Chattr adds the identities to sort)."""
    return [
        {"label": "Names to match", "count": names_waiting(box), "href": NAMES_HREF,
         "act": "Match", "served": True}
    ]  # fmt: skip


def _collector_name(key: str) -> str:
    try:
        from caixa.collectors.registry import discover

        found = discover().get(key)
        return str(found.info.name) if found is not None else key
    except Exception:
        return key


def recent(box: Box) -> list[dict[str, str]]:
    """The last five imports that added something (one that added nothing is not news). Every
    messages source is recorded as Chattr's: it shows as Messages."""
    return [
        {"date": str(started)[:10],
         "name": "Messages" if collector == "chattr" else _collector_name(str(collector)),
         "added": f"{int(inserted or 0):,} added"}
        for collector, started, inserted in _rows(
            box,
            "SELECT collector, started_at, inserted FROM imports WHERE inserted > 0 "
            "ORDER BY started_at DESC, id DESC LIMIT 5",
        )
    ]  # fmt: skip


#: Where the find box sends a tag: the documents' page, which has the tags to choose from.
PDF_PAGE = "Documents/PDF/PDF.html"
_SAFE = "/()@"


def find(box: Box) -> list[dict[str, Any]]:
    """What the find box can look for that only the box knows: each document (by its title, with
    its year and author, and its tags as other names) and each tag, the social posts and albums, the
    artists, albums and songs of its vaults, and the notes. A tag that is the name of an identity has that
    identity's own row instead."""
    from urllib.parse import quote

    from caixa.identities import fold

    if not box.master_path.exists():
        return []
    found: list[dict[str, Any]] = []
    with box.master(read_only=True) as master:
        db = master.connection
        try:
            named = {fold(str(r[0])) for r in db.execute("SELECT name FROM people")}
            named |= {fold(str(r[0])) for r in db.execute("SELECT value FROM aliases WHERE kind = 'name'")}
            tags: dict[str, list[str]] = {}
            for item, tag in db.execute("SELECT item_id, tag FROM document_tags ORDER BY tag"):
                tags.setdefault(str(item), []).append(str(tag))
            from caixa.identities.tags import organized_tags

            for item, written in organized_tags(master).items():  # the owner's, in file names
                have = {fold(t) for t in tags.get(item, [])}
                tags[item] = tags.get(item, []) + [t for t in written if fold(t) not in have]
            documents = db.execute(
                "SELECT d.item_id, d.title, d.original_filename, d.date, a.name, i.file_path "
                "FROM documents d JOIN items i ON i.id = d.item_id "
                "LEFT JOIN authors a ON a.id = d.author_id ORDER BY d.date, d.title"
            ).fetchall()
        except Exception:  # an older database, before these tables
            return []
    counts: dict[str, int] = {}
    shown: dict[str, str] = {}  # a tag as first written, by its folded form
    for item, title, original, date, author, path in documents:
        if not path:
            continue
        mine = [t for t in tags.get(str(item), []) if fold(t) not in named]
        line = " \u00b7 ".join(str(part) for part in (str(date or "")[:4], author) if part)
        found.append({"n": str(title or original), "k": "document", "h": quote(str(path), safe=_SAFE),
                      "s": line, "a": mine})  # fmt: skip
        for tag in dict.fromkeys(mine):
            key = fold(tag)
            shown.setdefault(key, tag)
            counts[key] = counts.get(key, 0) + 1
    found += [
        {"n": shown[key], "k": "tag", "h": PDF_PAGE,
         "s": f"{n:,} document{'' if n == 1 else 's'}", "a": []}
        for key, n in sorted(counts.items())
    ]  # fmt: skip
    from caixa.obsidian.pages import found as notes
    from caixa.social.find import rows as social_rows
    from caixa.vaults.find import rows as vault_rows

    return found + social_rows(box) + vault_rows(box) + notes(box)


def overview(box: Box) -> dict[str, Any]:
    """The `overview` Chattr's index takes (`chattr.pages._overview` says what each part is)."""
    from caixa.obsidian.pages import sources as note_sources
    from caixa.photos.pages import source as photo_source
    from caixa.documents.people import on_pages
    from caixa.photos.people import faces
    from caixa.social.dashboard import sources as social_sources
    from caixa.vaults.pages import sources as vault_sources

    photos = photo_source(box)
    seen = on_pages(box)
    return {
        "documents": documents(box),
        # Facebook, Instagram (Social, D15), the photos (Phase1-QfotoIntegration, D13), the audio
        # (Phase1-QaudioIntegration, D16), the videos (QVideo, D36), and the notes (Obsidian, D35)
        "sources": social_sources(box) + ([photos] if photos else []) + vault_sources(box) + note_sources(box),
        "needs": needs(box),
        "names": {"count": names_waiting(box)},
        "find": find(box),
        "recent": recent(box),
        "kinds": kinds(box),
        "identity_aliases": identity_aliases(box),
        "extra_people": extra_people(box, seen),
        "identity_documents": identity_documents(box, seen),
        "faces": faces(box),
        "sidebar": str(box.caixa_dir / "sidebar.html"),  # (kept for the document pages)
    }


__all__ = ["documents", "identity_aliases", "kinds", "needs", "overview", "recent"]
