"""The Documents ▸ PDF view: the page that shows every document of the box by year and author.

`Documents/PDF/PDF.html` (named like the other document pages, after its folder) has a heat map
of the documents' dates, a year range, each year's authors as tiles, Unrecognized and To review,
and every document as a short entry that a filter box narrows by its words. The box's index links
to it from its sidebar (`index_links`, given to Chattr's generic slot for links).
"""

from __future__ import annotations

import re
from typing import Any, Optional

from caixa.box import Box

#: Where the view is, relative to the box.
VIEW = "Documents/PDF/PDF.html"


def pdf_count(box: Box) -> int:
    """How many PDF documents the box holds (0 before its first, or in an older database)."""
    if not box.master_path.exists():
        return 0
    with box.master(read_only=True) as master:
        try:
            (count,) = master.connection.execute(
                "SELECT COUNT(*) FROM documents WHERE format = 'pdf'"
            ).fetchone()
        except Exception:  # an older database, before documents
            return 0
    return int(count)


def index_links(box: Box) -> list[dict[str, Any]]:
    """The links the box's index shows for documents: **Documents** ▸ **PDF (n)**, or none."""
    count = pdf_count(box)
    if not count:
        return []
    return [{"group": "Documents", "links": [{"label": "PDF", "href": VIEW, "count": count}]}]


#: The PDF count in the link an index shows: Chattr's sidebar (`PDF <span class="n">2,116</span>`)
#: or the small index of a box with no messages (`Documents ▸ PDF</a> (3)`).
_SHOWN = re.compile(
    r'href="' + re.escape(VIEW) + r'">(?:<span class="dot c-out"></span>PDF <span class="n">'
    r"([\d,]+)</span>|Documents ▸ PDF</a> \((\d+)\))"
)


def shown_count(index: str) -> Optional[int]:
    """The PDF count an index's text shows, or None when it links no documents."""
    found = _SHOWN.search(index)
    if not found:
        return None
    return int((found.group(1) or found.group(2)).replace(",", ""))


def chattrs_index(box: Box) -> bool:
    """Whether the box's `index.html` is the one Chattr draws (its people, groups and mail)."""
    index = box.root / "index.html"
    if not index.is_file():
        return False
    with index.open(encoding="utf-8", errors="replace") as text:
        head = text.read(1 << 17)  # the body begins after Chattr's styles, some 20 KB in
    body = re.search(r"<body\b[^>]*>", head)
    return bool(body and 'class="index-page"' in body.group(0))


def _plain(text: str) -> str:
    import unicodedata

    decomposed = unicodedata.normalize("NFKD", text or "")
    return " ".join(
        "".join(c for c in decomposed if not unicodedata.combining(c)).casefold().split()
    )


def _initials(name: str) -> str:
    words = [
        w for w in name.replace(",", " ").split() if w[:1].isalpha() and len(w) > 2
    ] or name.split()
    return "".join(w[0].upper() for w in words[:2]) or "?"


def _hue(name: str) -> str:
    import zlib

    return f"hsl({zlib.crc32(name.encode('utf-8')) % 360}, 38%, 46%)"


#: The four steps of a heat map, from the fewest documents in a month to the most (R7, D19).
HEAT_LEVELS = 4
#: The years the page shows at once; the chevrons open the rest.
WINDOW = 5
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")  # fmt: skip
#: How an author stands with the box's identities: matched to one that is sorted, to one that is not
#: sorted yet, or to none.
GROUPS = (("matched", "Matched"), ("unrecognized", "Unrecognized"), ("unassigned", "Unassigned"))


def view_context(
    documents: list[dict[str, Any]],
    tags: dict[str, list[str]],
    identities: Optional[dict[str, dict[str, str]]] = None,
) -> dict[str, Any]:
    """What the view page shows (paths relative to `Documents/PDF/`).

    `identities` says, for an author's name, its `kind` ("Business" or "Person") and its `group`
    (matched, unassigned or unrecognized); an author it does not know is unrecognized."""
    import json
    import os
    from collections import defaultdict
    from pathlib import PurePosixPath
    from urllib.parse import quote

    from caixa.documents.evidence import TYPE_LABELS
    from caixa.documents.pages import _when

    folder = PurePosixPath(VIEW).parent
    known = identities or {}

    def rel(path: str) -> str:
        return quote(os.path.relpath(path, folder).replace(os.sep, "/"), safe="/()#")

    people: dict[str, dict[str, Any]] = {}
    months: dict[tuple[int, int], int] = defaultdict(int)
    tag_counts: dict[str, int] = defaultdict(int)
    for document in documents:
        path = PurePosixPath(document["file_path"])
        date = document["date"] or ""
        year = date[:4] if date[:4].isdigit() else ""
        if len(date) >= 7 and year:
            months[(int(year), int(date[5:7]))] += 1
        mine = tags.get(document["item_id"], [])
        for tag in mine:
            tag_counts[tag] += 1
        unrecognized = path.parent.name == "Unrecognized"
        if not unrecognized and len(path.parts) < 5:
            continue
        name = "Unrecognized" if unrecognized else path.parent.name
        entry = people.setdefault(name, {
            "name": name, "unrecognized": unrecognized, "counts": defaultdict(int),
            "hrefs": {}, "tags": set(), "words": set(),
        })  # fmt: skip
        entry["counts"][year or "undated"] += 1
        page = path.parent / f"{path.parent.name}.html"
        entry["hrefs"][year or "undated"] = rel(str(page))
        entry["tags"].update(mine)
        entry["words"].update(filter(None, [
            _plain(" ".join(filter(None, [document["title"] or path.name, document["author"],
                                          document["type"], document["category"], date,
                                          document["summary"], document["original_filename"], *mine])))
        ]))  # fmt: skip
    tiles = []
    for name, entry in sorted(people.items(), key=lambda item: item[0].casefold()):
        about = known.get(name, {})
        group = "unrecognized" if entry["unrecognized"] else about.get("group", "unrecognized")
        kind = "" if entry["unrecognized"] else about.get("kind", "Business")
        counts = dict(entry["counts"])
        dated = sorted(y for y in counts if y != "undated")
        latest = dated[-1] if dated else "undated"
        face = {"unrecognized": "#bf616a", "unassigned": "#4c566a"}.get(group, _hue(name))
        tiles.append({
            "name": name, "initials": "?" if entry["unrecognized"] else _initials(name), "face": face,
            "square": kind == "Business", "kind": kind, "group": group,
            "total": sum(counts.values()), "href": entry["hrefs"][latest],
            "counts": json.dumps(counts, sort_keys=True), "hrefs": json.dumps(entry["hrefs"], sort_keys=True),
            "tags": "|".join(sorted(entry["tags"])),
            "words": _plain(" ".join([name, *sorted(entry["words"]), *sorted(entry["tags"])])),
        })  # fmt: skip
    group_counts = {key: sum(1 for t in tiles if t["group"] == key) for key, _ in GROUPS}
    dated_years = sorted({y for y, _ in months} | {int(d["date"][:4]) for d in documents
                                                  if (d["date"] or "")[:4].isdigit()})
    heat_years = list(range(dated_years[0], dated_years[-1] + 1)) if dated_years else []
    busiest = max(months.values(), default=1)
    heat = [
        {"name": MONTHS[m - 1], "cells": [
            {"year": y,
             "level": 0 if not months.get((y, m)) else max(1, min(HEAT_LEVELS, -(-months[(y, m)] * HEAT_LEVELS // busiest))),
             "title": f"{MONTHS[m - 1]} {y}: {months[(y, m)]} document{'' if months[(y, m)] == 1 else 's'}"
             if months.get((y, m)) else f"{MONTHS[m - 1]} {y}: none"}
            for y in heat_years]}
        for m in range(1, 13)
    ]  # fmt: skip
    dated = [d["date"] for d in documents if d["date"]]
    span = ""
    if dated:
        first, last = _when(min(dated))[1], _when(max(dated))[1]
        span = first if first == last else f"from {first} to {last}"
    return {
        "count": f"{len(documents)} document{'' if len(documents) == 1 else 's'}",
        "span": span,
        "home": rel("index.html"),
        "authors": tiles,
        "groups": [{"key": "all", "label": "All", "n": len(tiles)}]
        + [{"key": k, "label": label, "n": group_counts[k]} for k, label in GROUPS],
        "tags": [{"tag": t, "n": n} for t, n in sorted(tag_counts.items())],
        "years_list": [str(y) for y in dated_years],
        "window": WINDOW,
        "heat_years": heat_years,
        "heat": heat,
        "types": [
            {"value": kind, "label": TYPE_LABELS.get(kind, kind.replace("_", " ").capitalize())}
            for kind in sorted({d["type"] for d in documents if d["type"]})
        ],
    }


__all__ = ["VIEW", "chattrs_index", "index_links", "pdf_count", "shown_count", "view_context"]
