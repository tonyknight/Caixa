"""Sending back the identities the first import made automatically (InterfaceUpdates D27).

Until round two, an author named in one of the owner's organized file names became a new identity at
once, with no category, as a business. Nobody decided that. `automatic` finds those that are
untouched since: not the owner, no category or subcategory, no names or addresses of their own, no
messages or mail (only links to documents as their author, and notes that link to that name), and nothing the owner decided about them
(no found name of another source matched to them). `send_back` forgets them, so their authors wait
as found names again, with their documents, to be matched to the identities that exist.
"""

from __future__ import annotations

from typing import Any

from caixa.master import Master

#: The names a report lists beside the count.
SAMPLE = 20


def automatic(master: Master) -> list[dict[str, Any]]:
    """The untouched identities made automatically from a PDF's author, with how many documents."""
    rows = master.connection.execute(
        "SELECT p.id, p.name, "
        "(SELECT COUNT(*) FROM documents d JOIN authors a ON a.id = d.author_id "
        " WHERE a.person_id = p.id) AS documents "
        "FROM people p WHERE p.is_owner = 0 AND p.category IS NULL AND p.subcategory_id IS NULL "
        "AND NOT EXISTS (SELECT 1 FROM aliases a WHERE a.person_id = p.id) "
        "AND EXISTS (SELECT 1 FROM authors a WHERE a.person_id = p.id) "
        "AND NOT EXISTS (SELECT 1 FROM item_people ip JOIN items i ON i.id = ip.item_id "
        " WHERE ip.person_id = p.id AND i.type NOT IN ('document', 'note')) "
        "AND NOT EXISTS (SELECT 1 FROM found_names f WHERE f.person_id = p.id AND f.source <> 'author') "
        "AND NOT EXISTS (SELECT 1 FROM mail_threads m WHERE m.home_person_id = p.id) "
        "ORDER BY p.name COLLATE NOCASE"
    ).fetchall()
    return [{"id": int(r[0]), "name": str(r[1]), "documents": int(r[2])} for r in rows]


def report(master: Master) -> dict[str, Any]:
    """What `send_back` would do: how many identities, how many documents, and some names."""
    found = automatic(master)
    return {
        "count": len(found),
        "documents": sum(f["documents"] for f in found),
        "names": [f["name"] for f in found[:SAMPLE]],
    }


def send_back(master: Master) -> dict[str, Any]:
    """Forget the automatic identities; their authors wait again as found names. Each document's link
    is noted in the change log. Returns the same report, of what was done."""
    from caixa.identities.authors import sync_authors

    done = report(master)
    for identity in automatic(master):
        items = [
            (str(r[0]), int(r[1] or 1))
            for r in master.connection.execute(
                "SELECT d.item_id, i.version FROM documents d JOIN authors a ON a.id = d.author_id "
                "JOIN items i ON i.id = d.item_id WHERE a.person_id = ?",
                (identity["id"],),
            )
        ]
        master.delete_person(identity["id"])
        for item, version in items:
            master.log_change(item, "link", version, None)
    sync_authors(master)  # (their authors wait as found names, with their documents)
    return done


__all__ = ["SAMPLE", "automatic", "report", "send_back"]
