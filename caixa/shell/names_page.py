"""Names to match (InterfaceUpdates R10): `People/Names to match.html`, the names imports found that
could be identities, beside the identities page (D10).

- **From disk:** the names waiting, most items first, each with where it came from and how many
  items, under tabs by source; and a note that matching a name needs Caixa running. Authors are
  all drawn; tags in file names, mostly words such as `[Banking]`, only the first `TAGS`.
- **Served** (`data-served`): `shell.js` (`Caixa.namesToMatch`) asks `identities.names` for each
  name's best match and why, and offers Match, Another…, New identity, Just a tag and Undo, each
  through its `identities.*` method.

Only authors count among what **Needs you** (`caixa.identities.tags`).
"""

from __future__ import annotations

import sqlite3
from typing import Any

from markupsafe import escape

PAGE = "People/Names to match.html"
TAGS = 500
#: Each source a found name can come from, as a tab and as a row says it.
SOURCES = (
    ("author", "PDF authors", "PDF author"),
    ("filename_tag", "Tags in file names", "Tag in a file name"),
)


def waiting(box: Any) -> list[dict[str, Any]]:
    """The names waiting: every author, then the tags in file names with the most items."""
    if not box.master_path.exists():
        return []
    found: list[dict[str, Any]] = []
    with box.master(read_only=True) as master:
        for source, limit in (("author", -1), ("filename_tag", TAGS)):
            try:
                rows = master.connection.execute(
                    "SELECT f.id, f.name, COUNT(DISTINCT i.item_id) FROM found_names f "
                    "LEFT JOIN found_name_items i ON i.found_name_id = f.id "
                    "WHERE f.source = ? AND f.status = 'pending' GROUP BY f.id "
                    "ORDER BY 3 DESC, f.name COLLATE NOCASE LIMIT ?",
                    (source, limit),
                ).fetchall()
            except sqlite3.Error:  # an older database
                return []
            found += [{"id": int(i), "name": str(n), "source": source, "items": int(c)}
                      for i, n, c in rows]  # fmt: skip
    return found


def _items(count: int) -> str:
    return f"{count:,} item{'' if count == 1 else 's'}"


def draw(box: Any, shell: Any) -> str:
    """The page's content (see the module text)."""
    said = {source: one for source, _, one in SOURCES}
    tabs = '<button type="button" class="pill" data-source="" aria-pressed="true">All</button>' + "".join(
        f'<button type="button" class="pill" data-source="{s}" aria-pressed="false">{label}</button>'
        for s, label, _ in SOURCES
    )
    rows = "".join(
        f'<li data-source="{n["source"]}" data-found="{n["id"]}"><span class="name">'
        f'{escape(n["name"])}</span> <span class="from">{said[n["source"]]}</span> '
        f'<span class="items">{_items(n["items"])}</span></li>'
        for n in waiting(box)
    )
    drawn = f'<ol class="names-drawn">{rows}</ol>' if rows else '<p class="empty">No names wait.</p>'
    return (
        '<div class="names-to-match">'
        f'<nav class="names-tabs" role="group" aria-label="Where from">{tabs}</nav>'
        '<p class="names-note" data-static>These are the names imports found that could be '
        "identities. Matching them needs Caixa running.</p>"
        f"{drawn}"
        '<div class="names-served" data-served hidden><p class="names-count" aria-live="polite">'
        '</p><ol class="names-rows"></ol></div>'
        '<div class="workbar" data-served hidden><span class="what"></span>'
        '<button type="button" class="update">Update the pages</button></div>'
        "</div>"
    )


__all__ = ["PAGE", "SOURCES", "TAGS", "draw", "waiting"]
