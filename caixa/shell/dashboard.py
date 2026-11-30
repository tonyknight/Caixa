"""The dashboard's content (InterfaceUpdates R4): what the box holds, at a glance, in parts whose
size never grows with the box.

- **Totals:** items, identities (All's count), the size of the files above `.caixa/`, the years.
- **Across the years:** one bar a year from the first to the last, stacked by source (Messages,
  Mail, Documents), on one scale.
- **Cards:** one per collection (`caixa.shell.draw` draws them), planned ones dashed.
- **Identities:** by category and by kind; never a name.
- **Needs you:** names to match, identities to sort, documents to review, each a link, with a
  button that only Caixa running shows (`data-served`).
- **Recently added:** the last five imports.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from caixa.box import Box

PEOPLE = "People/People.html"
PDF = "Documents/PDF/PDF.html"
NAMES = "People/Names to match.html"
SOURCES = ("messages", "mail", "documents")
SOURCE_LABELS = {"messages": "Messages", "mail": "Mail", "documents": "Documents"}
KIND_WORDS = {"person": ("person", "people"), "business": ("business", "businesses"),
              "organization": ("organization", "organizations")}  # fmt: skip


def plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def size_text(size: int) -> str:
    for unit, step in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if size >= step:
            return f"{size / step:,.1f} {unit}"
    return f"{size:,} bytes"


def disk_size(box: Box, skip: frozenset[str] = frozenset()) -> int:
    """The bytes of every file above `.caixa/`, but the shell's own pages and data (`skip`, and
    any `.data` folder): what the box holds, which drawing the dashboard does not change."""
    total = 0
    root = box.root
    stack = [box.root]
    while stack:
        folder = stack.pop()
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        for entry in entries:
            if entry.name in (".caixa", ".data") or entry.name.endswith(".part"):
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    if Path(entry.path).relative_to(root).as_posix() in skip:
                        continue
                    total += entry.stat(follow_symlinks=False).st_size
            except OSError:
                continue
    return total


def _rows(box: Box, sql: str, *params: Any) -> list[Any]:
    if not box.master_path.exists():
        return []
    with box.master(read_only=True) as master:
        try:
            return master.connection.execute(sql, params).fetchall()
        except Exception:  # an older database
            return []


def _one(box: Box, sql: str, *params: Any) -> int:
    rows = _rows(box, sql, *params)
    return int(rows[0][0] or 0) if rows else 0


def years(box: Box) -> list[dict[str, Any]]:
    """Every year from the first to the last, each source's items as a share of the busiest year."""
    found: dict[int, dict[str, int]] = {}
    for year, source, count in _rows(
        box,
        "SELECT substr(timestamp_utc, 1, 4), CASE WHEN type = 'document' THEN 'documents' "
        "WHEN service = 'Mail' THEN 'mail' ELSE 'messages' END, COUNT(*) FROM items "
        "WHERE timestamp_utc != '' GROUP BY 1, 2",
    ):
        if str(year).isdigit():
            found.setdefault(int(year), {})[str(source)] = int(count)
    if not found:
        return []
    top = max(sum(by.values()) for by in found.values()) or 1
    return [
        {"year": year, "total": sum(found.get(year, {}).values()),
         "bars": [{"source": s, "height": round(100 * found.get(year, {}).get(s, 0) / top, 1)}
                  for s in SOURCES if found.get(year, {}).get(s)]}
        for year in range(min(found), max(found) + 1)
    ]  # fmt: skip


def identities(box: Box, counts: dict[str, int]) -> dict[str, Any]:
    categories = [(label, counts.get(key, 0)) for key, label in (
        ("family", "Family"), ("friends", "Friends"), ("business", "Business"),
        ("acquaintance", "Acquaintances"), ("unassigned", "Unassigned"),
        ("unrecognized", "Unrecognized"))]  # fmt: skip
    kinds = dict(
        (str(kind), int(n))
        for kind, n in _rows(
            box, "SELECT kind, COUNT(*) FROM people WHERE is_owner = 0 GROUP BY kind"
        )
    )
    return {
        "categories": [{"label": label, "count": count} for label, count in categories],
        "kinds": [plural(kinds[k], *KIND_WORDS[k]) for k in KIND_WORDS if kinds.get(k)],
    }


def needs(box: Box, counts: dict[str, int]) -> list[dict[str, Any]]:
    names = _one(
        box, "SELECT COUNT(*) FROM found_names WHERE source = 'author' AND status = 'pending'"
    )
    review = _one(
        box, "SELECT COUNT(*) FROM documents WHERE review IS NOT NULL AND review NOT IN ('', '[]')"
    )
    return [
        {"label": "Names to match", "count": names, "page": NAMES, "act": "Match"},
        {"label": "Identities to sort", "count": counts.get("unassigned", 0),
         "page": f"{PEOPLE}#unassigned", "act": "Sort"},
        {"label": "Documents to review", "count": review, "page": PDF, "act": "Review"},
    ]  # fmt: skip


def _collector_name(key: str) -> str:
    try:
        from caixa.collectors.registry import discover

        found = discover().get(key)
        return str(found.info.name) if found is not None else key
    except Exception:
        return key


def recent(box: Box) -> list[dict[str, Any]]:
    """The last five imports that added something (one that added nothing, or a redraw, is not
    news). The messages sources are all recorded as Chattr's: they show as Messages."""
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


def totals(
    box: Box, counts: dict[str, int], span: str, skip: frozenset[str] = frozenset()
) -> list[dict[str, str]]:
    return [
        {"value": f"{_one(box, 'SELECT COUNT(*) FROM items'):,}", "label": "items"},
        {"value": f"{counts.get('all', 0):,}", "label": "identities"},
        {"value": size_text(disk_size(box, skip)), "label": "on disk"},
        {"value": span or "—", "label": "years"},
    ]


__all__ = ["disk_size", "identities", "needs", "plural", "recent", "size_text", "totals", "years"]
