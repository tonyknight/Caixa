"""The box's own sections (D2, D10, D12), registered on import.

- **Caixa**: All (every identity, and the handles and names waiting for one), with Unrecognized and
  Unassigned under it.
- **Identities**: Family, Friends, Business and Acquaintances.
- **Collections**: Group Texts, Mail, Documents with PDF under it; Photos, Video, Audio and Notes
  are planned.

The identities are views of `People/People.html`. The owner is not counted among them: the box is
theirs.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from typing import Any, Callable

from caixa.shell import collections, find, identities, identity_page, names_page
from caixa.shell.sections import Card, Child, Section, register

PEOPLE = "People/People.html"


def _master(box: Any, sql: str, *params: Any) -> int:
    if not box.master_path.exists():
        return 0
    with box.master(read_only=True) as master:
        try:
            row = master.connection.execute(sql, params).fetchone()
        except sqlite3.Error:
            return 0
    return int(row[0] or 0) if row else 0


def _chattr(box: Any, sql: str) -> int:
    database = box.work_dir("chattr") / "Database" / "chattr.sqlite"
    if not database.is_file():
        return 0
    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as db:
        try:
            row = db.execute(sql).fetchone()
        except sqlite3.Error:
            return 0
    return int(row[0] or 0) if row else 0


def _unresolved(box: Any) -> int:
    """Handles no one is named for yet (Chattr's Unrecognized)."""
    database = box.work_dir("chattr") / "Database" / "chattr.sqlite"
    if not database.is_file():
        return 0
    from chattr.database_manager import unresolved_rows

    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as db:
        try:
            return len(unresolved_rows(db))
        except sqlite3.Error:
            return 0


def _in_category(category: str) -> Callable[[Any], int]:
    def count(box: Any) -> int:
        return _master(
            box, "SELECT COUNT(*) FROM people WHERE is_owner = 0 AND category = ?", category
        )

    return count


def _waiting_authors(box: Any) -> int:
    return _master(
        box, "SELECT COUNT(*) FROM found_names WHERE source = 'author' AND status = 'pending'"
    )


def _unrecognized(box: Any) -> int:
    return _unresolved(box) + _waiting_authors(box) + _in_category("unrecognized")(box)


def _all(box: Any) -> int:
    people = _master(box, "SELECT COUNT(*) FROM people WHERE is_owner = 0")
    return people + _unresolved(box) + _waiting_authors(box)


def _pdfs(box: Any) -> int:
    from caixa.documents.view import pdf_count

    return pdf_count(box)


def _nothing(box: Any) -> int:
    return 0


def _plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def _group_card(box: Any) -> Card:
    count = _chattr(box, "SELECT COUNT(*) FROM conversations WHERE type = 'group'")
    return Card(count, _plural(count, "group conversation", "group conversations"))


def _mail_card(box: Any) -> Card:
    threads = _master(box, "SELECT COUNT(*) FROM mail_threads")
    accounts = _master(box, "SELECT COUNT(*) FROM accounts")
    return Card(threads, f"{_plural(threads, 'conversation', 'conversations')} · "
                         f"{_plural(accounts, 'account', 'accounts')}")  # fmt: skip


def _documents_card(box: Any) -> Card:
    count = _pdfs(box)
    review = _master(
        box, "SELECT COUNT(*) FROM documents WHERE review IS NOT NULL AND review NOT IN ('', '[]')"
    )
    return Card(count, f"{_plural(count, 'document', 'documents')} · {review:,} to review")


def _subcategories(category: str) -> Callable[[Any], list[Child]]:
    """A category's subcategories, two levels deep, by name, as today's index lists them: each
    counts the people in it and in its own subcategories."""

    def children(box: Any) -> list[Child]:
        if not box.master_path.exists():
            return []
        with box.master(read_only=True) as master:
            rows = [r for r in master.subcategories() if r["category"] == category]
        tops = sorted((r for r in rows if r["parent_id"] is None),
                      key=lambda r: str(r["name"]).casefold())  # fmt: skip
        found: list[Child] = []
        for top in tops:
            found.append(Child(f"sub-{top['id']}", str(top["name"]), f"{PEOPLE}#sub-{top['id']}",
                               int(top["people"]), 1, category, int(top["id"])))  # fmt: skip
            own = sorted((r for r in rows if r["parent_id"] == top["id"]),
                         key=lambda r: str(r["name"]).casefold())  # fmt: skip
            found += [
                Child(f"sub-{r['id']}", str(r["name"]), f"{PEOPLE}#sub-{r['id']}",
                      int(r["people"]), 2, category, int(r["id"]))
                for r in own
            ]  # fmt: skip
        return found

    return children


def _accounts(box: Any) -> list[Child]:
    """Mail's accounts, by name, each with its conversations (their pages: ticket 13)."""
    if not box.master_path.exists():
        return []
    with box.master(read_only=True) as master:
        try:
            rows = master.connection.execute(
                "SELECT a.name, COUNT(t.thread_key) FROM accounts a "
                "LEFT JOIN mail_threads t ON t.account_id = a.id "
                "GROUP BY a.id ORDER BY a.name COLLATE NOCASE"
            ).fetchall()
        except sqlite3.Error:
            return []
    return [Child(f"account-{n}", str(name), collections.account_page(str(name)), int(count))
            for n, (name, count) in enumerate(rows, start=1)]  # fmt: skip


BUILT_IN = (
    Section("all", "All", "caixa", 10, f"{PEOPLE}#all", _all, draw=identities.draw,
            data=identities.data, served=("people.categorize", "people.merge", "people.rename",
                                          "people.delete", "people.link")),
    Section("unrecognized", "Unrecognized", "caixa", 11, f"{PEOPLE}#unrecognized",
            _unrecognized, parent="all"),
    Section("names", "Names to match", "caixa", 12, names_page.PAGE, _waiting_authors,
            parent="unrecognized", draw=names_page.draw,
            served=("identities.names", "identities.match", "identities.new", "identities.tag",
                    "identities.undo")),
    Section("unassigned", "Unassigned", "caixa", 13, f"{PEOPLE}#unassigned",
            lambda box: _master(box, "SELECT COUNT(*) FROM people WHERE is_owner = 0 "
                                "AND category IS NULL"), parent="all", category=""),
    Section("family", "Family", "identities", 20, f"{PEOPLE}#family", _in_category("family"),
            children=_subcategories("family"), category="family"),
    Section("friends", "Friends", "identities", 21, f"{PEOPLE}#friends", _in_category("friends"),
            children=_subcategories("friends"), category="friends"),
    Section("business", "Business", "identities", 22, f"{PEOPLE}#business",
            _in_category("business"), children=_subcategories("business"), category="business"),
    Section("acquaintance", "Acquaintances", "identities", 23, f"{PEOPLE}#acquaintance",
            _in_category("acquaintance"), children=_subcategories("acquaintance"),
            category="acquaintance"),
    Section("group-texts", "Group Texts", "collections", 30, "Groups/Group Texts.html",
            lambda box: _chattr(box, "SELECT COUNT(*) FROM conversations WHERE type = 'group'"),
            roles=("participant",), card=_group_card, draw=collections.group_texts),
    Section("mail", "Mail", "collections", 40, "Mail/Mail.html",
            lambda box: _master(box, "SELECT COUNT(*) FROM mail_threads"),
            roles=("sender", "recipient"), children=_accounts, card=_mail_card,
            draw=collections.mail_pages, data=collections.mail_data),
    Section("documents", "Documents", "collections", 50, "Documents/PDF/PDF.html", _pdfs,
            card=_documents_card),
    Section("pdf", "PDF", "collections", 51, "Documents/PDF/PDF.html", _pdfs, parent="documents",
            roles=("author", "mentioned", "named"),
            served=("documents.search", "documents.update", "documents.authors")),
    Section("identity-pages", "Identity pages", "collections", 99, "People/(identity pages)",
            identity_page.count, draw=identity_page.pages, data=identity_page.data, hidden=True),
    Section("find", "Find", "collections", 98, "index.html", find.count, data=find.data,
            served=("documents.search",), hidden=True),
    Section("photos", "Photos", "collections", 60, "Photos/Photos.html", _nothing, planned=True),
    Section("video", "Video", "collections", 70, "Video/Video.html", _nothing, planned=True),
    Section("audio", "Audio", "collections", 80, "Audio/Audio.html", _nothing, planned=True),
    Section("notes", "Notes", "collections", 90, "Notes/Notes.html", _nothing, planned=True),
)  # fmt: skip

for _section in BUILT_IN:
    register(_section)

__all__ = ["BUILT_IN", "PEOPLE"]
