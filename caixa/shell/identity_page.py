"""Every identity's page, and every group's (InterfaceUpdates R8, D7), drawn by Caixa.

`People/<Name>/<Name>.html` for every identity linked to an item but the owner (those with
documents only too), for
everyone Chattr met who is no identity yet (a handle, or an address with a name; Unrecognized), and
`Groups/<Name>/<Name>.html` for every group. Each page carries its manifest (`data-identity`):
its name, kind and category; its years and its sources with their counts; how it is linked (by
role); the identities and groups it shares the most items with; a week-by-week count for each
year (`weeks`, 54 a year), so the calendar shows every year without loading every entry; and each
year's pieces, linked from the page: Chattr's entries (from its lists, `chattr_lists`) and the
documents' (`<folder>/.data/documents-<year>-1.js`, from `caixa.documents.entries`).

With scripts off, the latest year's newest `NEWEST` entries are in the page; the left bar, the
calendar and the entries by year are `shell.js`'s (`Caixa.identityPage`).
"""

from __future__ import annotations

import json
import posixpath
import sqlite3
from collections import defaultdict
from contextlib import closing
from typing import Any, Optional

from markupsafe import escape

from caixa.shell.chattr_lists import load
from caixa.shell.identities import attribute, page_of

NEWEST = 200
WEEKS = 54  # (%W: 00 to 53)
CATEGORY_LABELS = {"family": "Family", "friends": "Friends", "business": "Business",
                   "acquaintance": "Acquaintances", "unrecognized": "Unrecognized", "": "Unassigned"}  # fmt: skip
KIND_LABELS = {"person": "Person", "business": "Business", "organization": "Organization",
               "group": "Group"}  # fmt: skip


def _href(target: str, page: str) -> str:
    from urllib.parse import quote

    return quote(posixpath.relpath(target, posixpath.dirname(page)), safe="/()@")


def _identities(box: Any) -> list[dict[str, Any]]:
    if not box.master_path.exists():
        return []
    from caixa.shell.identities import removed

    with box.master(read_only=True) as master:
        gone = removed(box, master)
        return [
            {"id": int(r["id"]), "name": str(r["name"]), "kind": str(r["kind"]),
             "category": str(r["category"] or "")}
            for r in master.connection.execute(
                "SELECT id, name, kind, category FROM people WHERE is_owner = 0 "
                "AND id IN (SELECT person_id FROM item_people) ORDER BY name"
            )  # (an identity linked to nothing has no page: nothing to show)
            if int(r["id"]) not in gone
        ]  # fmt: skip


def _groups_in_common(db: Any, person: int) -> list[dict[str, Any]]:
    """The group conversations an identity is in, most items first: a group's messages are shown on
    its page (`Groups/<Name>/<Name>.html`), which is what the items record."""
    return [
        {"name": posixpath.basename(posixpath.dirname(str(path))), "count": int(n), "kind": "group",
         "page": str(path)}
        for path, n in db.execute(
            "SELECT i.file_path, COUNT(DISTINCT i.id) FROM item_people ip "
            "JOIN items i ON i.id = ip.item_id WHERE ip.person_id = ? "
            "AND i.file_path LIKE 'Groups/%' GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 5",
            (person,),
        )
    ]  # fmt: skip


def _facts(box: Any, person: int) -> dict[str, Any]:
    """An identity's years, sources, roles, weeks, and the identities and groups it shares items
    with."""
    with box.master(read_only=True) as master:
        db = master.connection
        mine = "FROM item_people ip JOIN items i ON i.id = ip.item_id WHERE ip.person_id = ?"
        years = [{"year": int(y), "count": int(n)} for y, n in db.execute(
            f"SELECT substr(i.timestamp_utc, 1, 4), COUNT(DISTINCT i.id) {mine} "
            "AND i.timestamp_utc != '' GROUP BY 1 ORDER BY 1", (person,)) if str(y).isdigit()]  # fmt: skip
        sources = [{"name": str(s), "count": int(n)} for s, n in db.execute(
            "SELECT CASE WHEN i.type = 'document' THEN 'PDF' ELSE COALESCE(i.service, i.collector) END, "
            f"COUNT(DISTINCT i.id) {mine} GROUP BY 1 ORDER BY 2 DESC", (person,))]  # fmt: skip
        roles = {str(r): int(n) for r, n in db.execute(
            f"SELECT ip.role, COUNT(*) {mine} GROUP BY ip.role ORDER BY 2 DESC", (person,))}  # fmt: skip
        weeks: dict[str, list[int]] = {}
        for year, week, count in db.execute(
            "SELECT substr(i.timestamp_utc, 1, 4), CAST(strftime('%W', substr(i.timestamp_utc, 1, 10)) "
            f"AS INTEGER), COUNT(DISTINCT i.id) {mine} AND i.timestamp_utc != '' GROUP BY 1, 2",
            (person,),
        ):
            if str(year).isdigit() and week is not None:
                weeks.setdefault(str(year), [0] * WEEKS)[int(week)] = int(count)
        names = [
            {"value": str(v), "kind": str(k), "service": s or None}
            for v, k, s in db.execute(
                "SELECT value, kind, service FROM aliases WHERE person_id = ? ORDER BY kind, value",
                (person,),
            )
        ]
        together = [
            {"name": str(name), "count": int(n), "kind": "identity", "page": page_of(str(name))}
            for name, n in db.execute(
                "SELECT p.name, COUNT(DISTINCT other.item_id) FROM item_people ip "
                "JOIN item_people other ON other.item_id = ip.item_id AND other.person_id != ip.person_id "
                "JOIN people p ON p.id = other.person_id "
                "WHERE ip.person_id = ? AND p.is_owner = 0 GROUP BY p.id ORDER BY 2 DESC, p.name LIMIT 5",
                (person,),
            )
        ]  # fmt: skip
        together += _groups_in_common(db, person)
    return {"years": years, "sources": sources, "roles": roles, "weeks": weeks,
            "together": together, "names": names}  # fmt: skip


def _documents_by_year(box: Any, person: int, page: str) -> dict[int, list[dict[str, Any]]]:
    from caixa.documents.entries import entries

    found: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for entry in entries(box, person, page):
        year = str(entry["t"])[:4]
        if year.isdigit():
            found[int(year)].append(entry)
    return dict(found)


def data(box: Any) -> dict[str, list[Any]]:
    """Each identity's documents by year, beside its page."""
    found: dict[str, list[Any]] = {}
    for identity in _identities(box):
        page = page_of(identity["name"])
        for year, rows in _documents_by_year(box, identity["id"], page).items():
            found[f"{posixpath.dirname(page)}/documents-{year}"] = rows
    return found


def _read_piece(box: Any, relative: str) -> list[dict[str, Any]]:
    try:
        text = (box.root / relative).read_text(encoding="utf-8")
        body = json.loads(text[text.index("(") + 1 : text.rindex(")")])
    except (OSError, ValueError):
        return []
    rows = body.get("rows") if isinstance(body, dict) else None
    return rows if isinstance(rows, list) else []


def _newest(box: Any, page: str, chattr_years: dict[int, list[str]],
            documents: dict[int, list[dict[str, Any]]]) -> str:  # fmt: skip
    """The latest year's newest entries, by day, for scripts off."""
    years = sorted(set(chattr_years) | set(documents))
    if not years:
        return ""
    latest = years[-1]
    rows = list(documents.get(latest, []))
    for relative in chattr_years.get(latest, []):
        rows += _read_piece(box, relative)
    rows.sort(key=lambda r: str(r.get("t") or ""), reverse=True)
    out, day = [], None
    for row in rows[:NEWEST]:
        if row.get("day") != day:
            day = row.get("day")
            out.append(f'<li class="day-label">{escape(row.get("label") or day or "")}</li>')
        out.append(
            f'<li data-source="{escape(row.get("source") or "")}">{row.get("html") or ""}</li>'
        )
    return "".join(out)


def _chattr_years(entry: Optional[dict[str, Any]]) -> dict[int, list[str]]:
    if not entry:
        return {}
    return {
        int(y["year"]): [str(p) for p in y.get("pieces") or []] for y in entry.get("years") or []
    }


def _page(environment: Any, page: str, manifest: dict[str, Any], newest: str) -> str:
    return str(environment.get_template("identity.html").render(
        manifest=manifest, manifest_attr=attribute(manifest), newest=newest,
        kind_label=KIND_LABELS.get(manifest["kind"], manifest["kind"]),
        category_label=CATEGORY_LABELS.get(manifest.get("category") or "", ""),
        conversations=any(s["name"] == "Mail" for s in manifest["sources"]),
    ))  # fmt: skip


def pages(box: Any, shell: Any) -> dict[str, tuple[str, str]]:
    """Every identity's page and every group's (see the module text)."""
    from markupsafe import Markup

    from caixa.shell.draw import _environment

    environment = _environment()
    lists = load(box)
    chattr = {str(p.get("path")): p for p in lists.get("people") or []}
    mine = shell.pieces.get("identity-pages", {})
    found: dict[str, tuple[str, str]] = {}
    for identity in _identities(box):
        page = page_of(identity["name"])
        folder = posixpath.dirname(page)
        chattr_years = _chattr_years(chattr.get(page))
        documents = _documents_by_year(box, identity["id"], page)
        facts = _facts(box, identity["id"])
        pieces: dict[str, list[str]] = defaultdict(list)
        for year, relatives in chattr_years.items():
            pieces[str(year)] += [_href(r, page) for r in relatives]
        for year in documents:
            pieces[str(year)] += mine.get(f"{folder}/documents-{year}", [])
        manifest = {
            "id": identity["id"], "name": identity["name"], "kind": identity["kind"],
            "category": identity["category"],
            **facts, "together": [{**t, "href": _href(t["page"], page)} for t in facts["together"]],
            "pieces": dict(pieces),
        }  # fmt: skip
        found[page] = (identity["name"], Markup(_page(environment, page, manifest,
                                                      _newest(box, page, chattr_years, documents))))  # fmt: skip
    # Chattr's people that are no identity yet (a handle, or an address with a name no one was
    # named for) and the groups: what Chattr knows of them, from its lists
    unnamed = [p for p in lists.get("people") or [] if str(p.get("path")) not in found]
    for group in [*unnamed, *(lists.get("groups") or [])]:
        page = str(group["path"])
        chattr_years = _chattr_years(group)
        is_group = group.get("kind") == "group"
        manifest = {
            "name": group["title"], "kind": "group" if is_group else "person",
            "category": None if is_group else "unrecognized",
            "years": [{"year": int(y["year"]), "count": int(y.get("entries") or 0)}
                      for y in group.get("years") or []],
            "sources": list(group.get("sources") or []), "roles": {}, "weeks": {}, "together": [],
            "pieces": {str(y): [_href(r, page) for r in rs] for y, rs in chattr_years.items()},
        }  # fmt: skip
        found[page] = (str(group["title"]),
                       Markup(_page(environment, page, manifest, _newest(box, page, chattr_years, {}))))  # fmt: skip
    return found


def count(box: Any) -> int:
    return 0


__all__ = ["NEWEST", "count", "data", "pages"]
