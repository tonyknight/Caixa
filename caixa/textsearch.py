"""Full-text search of messages, mail and notes (InterfaceUpdates D20, ticket 12).

`items_fts` (migration 9) indexes the text of every item but the documents' own, whose pages have
`documents_fts` (`caixa.documents.search`). A search is a typed query (the words must all be there;
"a phrase" in quotes; a prefix ending in *), accents and case aside, narrowed to one identity's
items, to some years, to some sources (an item's service: WhatsApp, Mail, …), best match first, each
with the words found shown in a snippet between square brackets. It only reads, so it also works
when the box is open read-only.
"""

from __future__ import annotations

from typing import Any, Optional, Sequence

from caixa.documents.search import fts_query
from caixa.master import Master
from caixa.obsidian import store

#: Words around a match in a snippet.
SNIPPET_WORDS = 24


def search_text(
    master: Master,
    query: str,
    *,
    person: Optional[int] = None,
    years: Optional[Sequence[str]] = None,
    sources: Optional[Sequence[str]] = None,
    notes: Optional[bool] = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """The items whose text holds what was typed, best first; none for an empty or unusable query.

    `person` is an identity's id (the items they sent, received or are named in), `years` years as
    text (`"2024"`), `sources` services as the box names them (`"WhatsApp"`, `"Mail"`),
    `notes` whether only the notes of vaults are looked in, or all but these. A note has its `title`."""
    matched = fts_query(query)
    if not matched:
        return []
    where, args = ["items_fts MATCH ?"], [matched]  # type: tuple[list[str], list[Any]]
    if person is not None:
        where.append("i.id IN (SELECT item_id FROM item_people WHERE person_id = ?)")
        args.append(int(person))
    if years:
        where.append(f"substr(i.timestamp_utc, 1, 4) IN ({', '.join('?' * len(years))})")
        args.extend(str(y) for y in years)
    if sources:
        where.append(f"i.service IN ({', '.join('?' * len(sources))})")
        args.extend(str(s) for s in sources)
    if notes is not None:
        where.append(f"i.type {'=' if notes else '!='} '{store.KIND}'")
    sql = (
        "SELECT i.id AS item_id, i.service, i.conversation, substr(i.timestamp_utc, 1, 10) AS date, "
        "i.file_path, i.anchor, "
        f"snippet(items_fts, 0, '[', ']', '…', {SNIPPET_WORDS}) AS snippet, bm25(items_fts) AS rank "
        "FROM items_fts JOIN items i ON i.id = items_fts.item_id "
        f"WHERE {' AND '.join(where)} ORDER BY rank, i.timestamp_utc DESC LIMIT ?"
    )
    try:
        rows = master.connection.execute(sql, (*args, max(1, min(int(limit), 500)))).fetchall()
    except Exception:  # a query FTS5 cannot read: nothing is found, which is not an error
        return []
    hits = [{**dict(row), "title": None} for row in rows]
    if in_notes := [hit for hit in hits if hit["service"] == store.SERVICE]:
        titles = store.titles_of(master, [str(hit["item_id"]) for hit in in_notes])
        for hit in in_notes:
            hit["title"] = titles.get(str(hit["item_id"]))
    return hits


def reindex(master: Master) -> int:
    """Index every item again (after something outside Caixa touched the database); how many."""
    db = master.connection
    db.execute("DELETE FROM items_fts")
    db.execute(
        "INSERT INTO items_fts (rowid, text, item_id) SELECT rowid, text, id FROM items "
        "WHERE type != 'document' AND text IS NOT NULL AND text != ''"
    )
    master.commit()
    return int(db.execute("SELECT COUNT(*) FROM items_fts").fetchone()[0])


__all__ = ["reindex", "search_text"]
