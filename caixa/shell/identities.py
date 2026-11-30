"""The identities page (InterfaceUpdates R6, D12): `People/People.html`, with All, Unrecognized,
Unassigned, each category and each subcategory as its views, and its data, the identities list.

One row per identity, kept small (5,000 make about 0.8 MB):

- `i` its id (None for a handle or a name waiting for an identity), `n` its name, `k` its kind,
  `c` its category (`""` unassigned, `unrecognized`), `s` its subcategory, `t` its items, `y` its
  first and last year, `a` the other names and handles to find it by, and `h` its page's link from
  `People/People.html` (`<Name>/<Name>.html`, as Chattr names a person's folder).

The rows are the people of the box (never the owner: the box is theirs), the handles no one is
named for, and the authors waiting for an identity. With scripts off, the first 100 by name are
plain links on the page; the tiles, the views, the filter, the kinds, the sort and the letter rail
are `shell.js`'s (`Caixa.identities`).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from typing import Any
from urllib.parse import quote

from markupsafe import escape

PEOPLE = "People/People.html"
FIRST = 100


def attribute(value: Any) -> str:
    """JSON for a single-quoted HTML attribute: only `&`, `'` and `<` need escaping there."""
    text = json.dumps(value, ensure_ascii=False)
    return text.replace("&", "&amp;").replace("'", "&#39;").replace("<", "&lt;")


def page_of(name: str) -> str:
    """An identity's page in the box: `People/<Name>/<Name>.html`, named as Chattr names them."""
    from chattr.attachment_manager import safe_name

    folder = safe_name(name, "Unknown")
    return f"People/{folder}/{folder}.html"


def removed(box: Any, master: Any) -> set[int]:
    """The identities the owner removed (`caixa.owner`'s removed list, by name or by a handle of
    theirs): kept in the box for what they share with others, but shown nowhere."""
    from caixa import owner, settings

    try:
        listed = owner.load(box)["removed"]
    except Exception:  # no preference file, or an unreadable one: nobody was removed
        return set()
    match = owner.removed_matcher(listed, str(settings.load(box).get("contacts.region") or "US"))
    if match is None:
        return set()
    found = {int(r[0]) for r in master.connection.execute("SELECT id, name FROM people")
             if match("", "", str(r[1]))}  # fmt: skip
    for person, kind, value, service in master.connection.execute(
        "SELECT person_id, kind, value, service FROM aliases WHERE kind != 'name'"
    ):
        services = {str(service or ""), "Mail" if kind == "email" else ""}
        if any(match(name, str(value), None) for name in services):
            found.add(int(person))
    return found


def _link(name: str) -> str:
    """An identity's page as a link from `People/People.html`."""
    return quote(page_of(name)[len("People/") :], safe="/()@")


def _people(box: Any) -> list[dict[str, Any]]:
    if not box.master_path.exists():
        return []
    with box.master(read_only=True) as master:
        db = master.connection
        names: dict[int, list[str]] = {}
        for person, value in db.execute("SELECT person_id, value FROM aliases"):
            names.setdefault(int(person), []).append(str(value))
        items = {
            int(r[0]): (int(r[1]), r[2], r[3])
            for r in db.execute(
                "SELECT ip.person_id, COUNT(DISTINCT ip.item_id), MIN(substr(i.timestamp_utc, 1, 4)), "
                "MAX(substr(i.timestamp_utc, 1, 4)) FROM item_people ip "
                "JOIN items i ON i.id = ip.item_id GROUP BY ip.person_id"
            )
        }
        rows = []
        gone = removed(box, master)
        for row in db.execute(
            "SELECT id, name, kind, category, subcategory_id FROM people WHERE is_owner = 0"
        ):
            if int(row["id"]) in gone:
                continue
            count, first, last = items.get(int(row["id"]), (0, None, None))
            rows.append({
                "i": int(row["id"]), "n": str(row["name"]), "k": str(row["kind"]),
                "c": str(row["category"] or ""), "s": row["subcategory_id"], "t": count,
                "y": [int(first), int(last)] if first and last else [],
                "a": names.get(int(row["id"]), []),
                "h": _link(str(row["name"])) if count else None,  # linked to nothing: no page
            })  # fmt: skip
        try:
            waiting = db.execute(
                "SELECT f.name, COUNT(DISTINCT i.item_id) FROM found_names f "
                "LEFT JOIN found_name_items i ON i.found_name_id = f.id "
                "WHERE f.source = 'author' AND f.status = 'pending' GROUP BY f.id"
            ).fetchall()
        except sqlite3.Error:
            waiting = []
        rows += [
            {"i": None, "n": str(name), "k": "business", "c": "unrecognized", "s": None,
             "t": int(count), "y": [], "a": [], "h": None}
            for name, count in waiting
        ]  # fmt: skip
    return rows


def _handles(box: Any) -> list[dict[str, Any]]:
    """The handles no one is named for (Chattr's Unrecognized), each with its own page."""
    database = box.work_dir("chattr") / "Database" / "chattr.sqlite"
    if not database.is_file():
        return []
    from chattr.database_manager import unresolved_rows

    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        try:
            found = unresolved_rows(db)
        except sqlite3.Error:
            return []
    return [_handle_row(handle) for handle in found]


def _handle_row(handle: dict[str, Any]) -> dict[str, Any]:
    """A handle no one is named for, as a row: `x` says which, so it can be named."""
    label = str(handle.get("display_name") or handle["identifier"])
    first = str(handle.get("first_seen") or "")[:4]
    last = str(handle.get("last_seen") or "")[:4]
    return {
        "i": None, "n": label, "k": "person", "c": "unrecognized", "s": None,
        "t": int(handle.get("messages") or 0),
        "y": [int(first), int(last)] if first.isdigit() and last.isdigit() else [],
        "a": [str(handle["identifier"]), str(handle["service"])], "h": _link(label),
        "x": {"service": str(handle["service"]), "identifier": str(handle["identifier"])},
    }  # fmt: skip


def rows(box: Any) -> list[dict[str, Any]]:
    """Every identity's row, by name."""
    return sorted(_people(box) + _handles(box), key=lambda r: (r["n"].casefold(), r["n"]))


def data(box: Any) -> dict[str, list[Any]]:
    return {"identities": rows(box)}


def _subcategories(box: Any) -> dict[str, Any]:
    if not box.master_path.exists():
        return {}
    with box.master(read_only=True) as master:
        return {str(r["id"]): r["parent_id"] for r in master.subcategories()}


def _tools() -> str:
    """The authoring tools and the work bar: only Caixa running shows them (`data-served`)."""
    moves = "".join(f'<button type="button" class="pill" data-move="{k}">{label}</button>'
                    for k, label in (("family", "Family"), ("friends", "Friends"),
                                     ("business", "Business"), ("acquaintance", "Acquaintances"),
                                     ("", "None")))  # fmt: skip
    kinds = "".join(f'<button type="button" class="pill" data-set-kind="{k}">{label}</button>'
                    for k, label in (("person", "Person"), ("business", "Business"),
                                     ("organization", "Organization")))  # fmt: skip
    acts = "".join(f'<button type="button" class="pill" data-act="{k}">{label}</button>'
                   for k, label in (("rename", "Rename"), ("merge", "Merge"), ("delete", "Delete"),
                                    ("name", "Name…")))  # fmt: skip
    return (
        '<div class="identities-authoring" data-served hidden><span class="picked" aria-live="polite">'
        f"</span><span>Move to:</span>{moves}<span>Kind:</span>{kinds}{acts}</div>"
        '<div class="workbar" data-served hidden><span class="what"></span>'
        '<button type="button" class="update">Update the pages</button></div>'
    )


def draw(box: Any, shell: Any) -> str:
    """The identities page's content (see the module text)."""
    pieces = shell.pieces.get("all", {}).get("identities", [])
    first = rows(box)[:FIRST]
    links = "".join(
        (
            f'<li><a href="{escape(r["h"])}">{escape(r["n"])}</a></li>'
            if r["h"]
            else f"<li>{escape(r['n'])}</li>"
        )
        for r in first
    )
    letters = "".join(f'<button type="button" data-letter="{c}">{c}</button>'
                      for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ#")  # fmt: skip
    kinds = "".join(
        f'<button type="button" class="pill" data-kind="{k}" aria-pressed="{str(k == "").lower()}">'
        f"{label}</button>"
        for k, label in (("", "All kinds"), ("person", "People"), ("business", "Businesses"),
                         ("organization", "Organizations"))
    )  # fmt: skip
    sorts = "".join(
        f'<button type="button" class="pill" data-sort="{k}" aria-pressed="{str(k == "name").lower()}">'
        f"{label}</button>"
        for k, label in (("name", "Name"), ("items", "Most items"), ("latest", "Latest"))
    )
    return (
        f"<div class=\"identities\" data-pieces='{attribute(pieces)}' "
        f"data-subs='{attribute(_subcategories(box))}'>"
        f"{_tools()}"
        '<p class="identities-count" aria-live="polite"></p>'
        '<div class="identities-tools"><label>Filter by name, handle or alias '
        '<input type="search" class="identities-filter" placeholder="Type a name…"></label>'
        f'<span class="identities-kinds" role="group" aria-label="Kinds">{kinds}</span>'
        f'<span class="identities-sort" role="group" aria-label="Sort">{sorts}</span></div>'
        f'<nav class="identities-letters" aria-label="Jump to a letter">{letters}</nav>'
        '<div class="identities-tiles shell-scroll"></div>'
        f'<ol class="identities-first">{links}</ol>'
        "</div>"
    )


__all__ = ["FIRST", "PEOPLE", "data", "draw", "page_of", "removed", "rows"]
