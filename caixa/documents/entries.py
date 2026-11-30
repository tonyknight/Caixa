"""Documents as entries on an identity's page (InterfaceUpdates R8, ticket 20261130-14).

`entries(box, person_id, page)` gives each document linked to the identity (as its author, or
naming it: `author`, `named`, `mentioned`) as an entry the identity page shows among the others:
`{t, source: "PDF", day, label, role, html}`. The `html` is a small card, everything it says
escaped: the document's title (linking to its card on its author's page), its date at its
precision, how it names them, and **Open** (the PDF, which the overlay opens over the page). Its
links are relative to `page`, the identity page's path in the box.
"""

from __future__ import annotations

import posixpath
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote

from markupsafe import escape

ROLES = ("author", "named", "mentioned")
SAYS = {"author": "by them", "named": "names them", "mentioned": "names them"}


def _link(target: str, page: str) -> str:
    return quote(posixpath.relpath(target, posixpath.dirname(page)), safe="/()@#")


def entries(box: Any, person_id: int, page: str) -> list[dict[str, Any]]:
    """The identity's documents, by date (see the module text)."""
    from caixa.documents.pages import _when

    if not box.master_path.exists():
        return []
    with box.master(read_only=True) as master:
        try:
            rows = master.connection.execute(
                "SELECT d.item_id, ip.role, d.title, d.date, d.original_filename, i.file_path, "
                "i.timestamp_utc, a.name AS author FROM item_people ip "
                "JOIN documents d ON d.item_id = ip.item_id JOIN items i ON i.id = d.item_id "
                "LEFT JOIN authors a ON a.id = d.author_id "
                f"WHERE ip.person_id = ? AND ip.role IN ({', '.join('?' for _ in ROLES)}) "
                "ORDER BY i.timestamp_utc, d.item_id",
                (person_id, *ROLES),
            ).fetchall()
        except Exception:  # an older database, before documents
            return []
    found = []
    seen: set[str] = set()
    for row in rows:
        if row["item_id"] in seen:  # (an author named in their own document: one entry)
            continue
        seen.add(row["item_id"])
        path = str(row["file_path"])
        folder = PurePosixPath(path).parent
        title = row["title"] or PurePosixPath(path).name
        iso, when = _when(row["date"])
        anchor = str(row["item_id"]).split(":", 1)[-1][:16]  # its card's id (`pages.card`)
        author_page = f"{folder}/{folder.name}.html"
        html = (
            '<article class="entry k-document">'
            f'<div class="meta"><span class="badge s-pdf">PDF</span>'
            f'<span class="author">{escape(row["author"] or "")}</span>'
            f'<span class="role">{escape(SAYS[str(row["role"])])}</span>'
            f'<time{f" datetime={chr(34)}{escape(iso)}{chr(34)}" if iso else ""}>{escape(when)}</time></div>'
            f'<div class="body"><a href="{escape(_link(author_page, page))}#d-{escape(anchor)}">'
            f"{escape(title)}</a></div>"
            f'<a class="open-document" href="{escape(_link(path, page))}" data-title="{escape(title)}">Open</a>'
            "</article>"
        )
        found.append({
            "t": str(row["timestamp_utc"] or ""), "source": "PDF", "role": str(row["role"]),
            "day": (iso or "")[:10], "label": when, "html": html,
        })  # fmt: skip
    return found


__all__ = ["ROLES", "entries"]
