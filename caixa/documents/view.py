"""The Documents ▸ PDF view: the page that shows every document of the box as a row.

`Documents/PDF/PDF.html` (named like the other document pages, after its folder) has a heat map of
the documents' dates, a year range, category buttons, tags and, as rows, every document: its date,
title, identity (with its category) and tags. The page carries the first screen of rows and the rest
are data pieces beside it (`.data/documents-<n>.js`), so a box of thousands is as light as the
index's lists. There are no author tiles and no author pages (R18). The box's index links to the
page from its sidebar (`index_links`, given to Chattr's generic slot for links).
"""

from __future__ import annotations

import re
from typing import Any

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
    """The links the box's index shows beside its people: **Photos (n)**, on its own beside Mail, then
    **Audio** ▸, **Video** ▸ and **Obsidian** ▸ each vault, **Documents** ▸ **PDF (n)** and **Social** ▸ each platform imported
    (`caixa.social.sidebar`); none for what the box lacks."""
    from caixa.obsidian.pages import links as note_links
    from caixa.photos.pages import links as photo_links
    from caixa.social.sidebar import social_links
    from caixa.vaults.pages import links as vault_links

    count = pdf_count(box)
    documents = [{"group": "Documents", "links": [{"label": "PDF", "href": VIEW, "count": count}]}] if count else []
    return photo_links(box) + vault_links(box) + note_links(box) + documents + social_links(box)


#: The PDF count in the link an index shows: Chattr's sidebar (`PDF <span class="n">2,116</span>`)
#: or the small index of a box with no messages (`Documents ▸ PDF</a> (3)`).
_SHOWN = re.compile(
    r'href="' + re.escape(VIEW) + r'">(?:<span class="dot c-out"></span>PDF <span class="n">'
    r"([\d,]+)</span>|Documents ▸ PDF</a> \((\d+)\))"
)


def shown_count(index: str) -> int | None:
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


#: The four steps of a heat map, from the fewest documents in a month to the most (R7, D19).
HEAT_LEVELS = 7  # the shades of the heat map (`chattr.pages.heat_levels` spreads the months over them)
#: The years the page shows at once; the chevrons open the rest.
WINDOW = 5
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")  # fmt: skip
#: The category buttons, in order: what each is called and the key a row's category matches. A row
#: whose identity has no category yet is `unassigned` (its `data-category` is empty), a name nobody
#: has matched is `unrecognized`.
BUTTONS = (("all", "All"), ("family", "Family"), ("friends", "Friends"), ("business", "Business"),
           ("acquaintance", "Acquaintances"), ("unassigned", "Unassigned"),
           ("unrecognized", "Unrecognized"))  # fmt: skip
#: The rows the page itself carries (its first screen); the rest are in pieces of data beside it.
FIRST_SCREEN = 60
#: Where the pieces are, beside the page.
DATA = ".data"
KEY = "documents"


def row_of(document: dict[str, Any], tags: list[str], about: dict[str, Any], folder: Any) -> dict[str, Any]:
    """What one document's row shows. `about` is its identity: `category` (a key, "" when it has
    none yet), `matched` (False for a name nobody has matched) and `href` (its page, when it has
    one, relative to the box)."""
    import os
    from pathlib import PurePosixPath
    from urllib.parse import quote

    from caixa.documents.evidence import TYPE_LABELS
    from caixa.documents.pages import CATEGORY_LABELS, REASONS, _when

    path = PurePosixPath(document["file_path"])
    date = document["date"] or ""
    iso, when = _when(document["date"])
    title = document["title"] or path.stem
    unrecognized = path.parent.name == "Unrecognized" or not document["author"]
    category = "unrecognized" if unrecognized or not about.get("matched") else str(about.get("category") or "")
    identity = "Unrecognized" if unrecognized else str(about.get("name") or document["author"])
    href = about.get("href") if not unrecognized else None
    return {
        "item": str(document["item_id"]),
        "title": title,
        "iso": date,
        "when": when if iso else "Undated",
        "year": date[:4] if date[:4].isdigit() else "",
        "category": category,
        "identity": identity,
        "matched": bool(about.get("matched")) and not unrecognized,
        "path": "Unrecognized" if unrecognized else str(about.get("path") or "Unrecognized"),
        "identity_href": quote(os.path.relpath(href, folder).replace(os.sep, "/"), safe="/()") if href else "",
        "tags": list(tags),
        "href": quote(os.path.relpath(str(path), folder).replace(os.sep, "/"), safe="/()#"),
        "summary": str(document.get("summary") or ""),
        "summary_by": str(document.get("summary_model") or "a model") if document.get("summary") else "",
        "attention": "; ".join(REASONS.get(r, r) for r in document.get("review") or []),
        "words": _plain(" ".join(filter(None, [
            title, identity, TYPE_LABELS.get(document["type"] or "", document["type"] or ""),
            CATEGORY_LABELS.get(document["category"] or "", ""), date, document["summary"],
            document["original_filename"], *tags,
        ]))),
    }  # fmt: skip


def view_context(
    documents: list[dict[str, Any]],
    tags: dict[str, list[str]],
    identities: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """What the view page shows (paths relative to `Documents/PDF/`).

    `identities` says, for an author's name, its `category`, whether it is `matched`, its page (`href`) and
    a picture of its face (`face`, both relative to the box); an author it does not know is unrecognized."""
    import os
    from collections import defaultdict
    from pathlib import PurePosixPath
    from urllib.parse import quote

    from caixa.documents.evidence import TYPE_LABELS
    from caixa.documents.pages import _environment, _when

    folder = PurePosixPath(VIEW).parent
    known = identities or {}
    months: dict[tuple[int, int], int] = defaultdict(int)
    tag_counts: dict[str, int] = defaultdict(int)
    made: list[dict[str, Any]] = []
    for document in documents:
        date = document["date"] or ""
        if len(date) >= 7 and date[:4].isdigit():
            months[(int(date[:4]), int(date[5:7]))] += 1
        mine = tags.get(document["item_id"], [])
        for tag in mine:
            tag_counts[tag] += 1
        made.append(row_of(document, mine, known.get(str(document["author"]), {}), folder))
    made.sort(key=lambda r: (r["iso"] == "", _newest(r["iso"]), r["title"].casefold()))
    template = _environment().get_template("rows.html").module.row
    html = [str(template(r)).strip() for r in made]
    counts = {key: 0 for key, _ in BUTTONS}
    for r in made:
        counts["all"] += 1
        counts[r["category"] or "unassigned"] += 1
    dated_years = sorted({r["year"] for r in made if r["year"]})
    heat_years = list(range(int(dated_years[0]), int(dated_years[-1]) + 1)) if dated_years else []
    from chattr.pages import heat_levels

    shade = heat_levels(dict(months), HEAT_LEVELS)  # (spread by how this box's months are distributed)
    heat = [
        {"name": MONTHS[m - 1], "cells": [
            {"year": y,
             "level": shade.get((y, m), 0),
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
    rest = html[FIRST_SCREEN:]
    from chattr import datapieces

    return {
        "count": f"{len(documents)} document{'' if len(documents) == 1 else 's'}",
        "faces": {
            one["name"]: quote(os.path.relpath(one["face"], folder).replace(os.sep, "/"), safe="/()")
            for one in known.values() if one.get("face")
        },
        "span": span,
        "home": quote(os.path.relpath("index.html", folder).replace(os.sep, "/"), safe="/"),
        "total": len(html),
        "rows": html[:FIRST_SCREEN],
        "rest": rest,
        "pieces": [f"{DATA}/{name}" for name, _ in datapieces.pieces(KEY, rest)] if rest else [],
        "groups": [{"key": key, "label": label, "n": counts[key]} for key, label in BUTTONS],
        "tags": [{"tag": t, "n": n} for t, n in sorted(tag_counts.items())],
        "years_list": dated_years,
        "window": WINDOW,
        "heat_years": heat_years,
        "heat": heat,
        "types": [
            {"value": kind, "label": TYPE_LABELS.get(kind, kind.replace("_", " ").capitalize())}
            for kind in sorted({d["type"] for d in documents if d["type"]})
        ],
    }


def _newest(date: str) -> str:
    """A sort key that puts the latest date first (an undated one is last, by the caller)."""
    return "".join(chr(0x10FFFF - ord(c)) for c in date)


def write_pieces(folder: Any, rest: list[str]) -> list[str]:
    """Write the rows past the first screen as data pieces in `folder` (Chattr's, the same the
    index's long lists use); returns the file names."""
    from pathlib import Path

    from chattr import datapieces

    return datapieces.write(Path(folder), KEY, rest)


__all__ = ["BUTTONS", "DATA", "FIRST_SCREEN", "VIEW", "chattrs_index", "index_links", "pdf_count", "row_of", "shown_count", "view_context", "write_pieces"]
