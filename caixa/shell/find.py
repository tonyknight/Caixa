"""The find index (InterfaceUpdates R11): names, other names, titles and tags, found from disk by the
find box on every page (`shell.js`, `Caixa.find`), which loads only the pieces for the letter typed.

The index is the data of the hidden section `find`, at the box's root (`.data/`):

- `find-<letter>`, one list per first letter (`a`–`z`, `0` for a digit, `_` for anything else). A
  row goes under the first letter of every word of its name and its other names, so `Costa` finds
  Ana Costa. Each row: `n` the name or title, `k` its kind (`identity`, `group`, `document`,
  `tag`), `h` its link from the box's root, `s` a line under it, `a` its other names.
- `find`, the manifest: one row per letter, `{"l": letter, "p": [its pieces from the root]}`.

The rows: the box's identities (never the owner; the box is theirs), Chattr's groups, the documents
(title, year, author, tags) and the documents' tags: those given by a model or the owner, and those
in the owner's file names (`[Travel]`), but a tag that names an identity, which has its own row.
"""

from __future__ import annotations

import sqlite3
from typing import Any
from urllib.parse import quote

from caixa.identities import fold
from caixa.shell.data import FOLDER, pieces

PDF = "Documents/PDF/PDF.html"
PEOPLE = "People/People.html"
SAFE = "/()@"


def letter(word: str) -> str:
    """The letter a word is found under: `a`–`z`, `0` for a digit, `_` for anything else."""
    first = fold(word)[:1]
    if "a" <= first <= "z":
        return first
    return "0" if first.isdigit() else "_"


def _letters(row: dict[str, Any]) -> set[str]:
    return {letter(w) for text in [row["n"], *row.get("a", [])] for w in str(text).split() if w}


def _plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def _master_rows(box: Any) -> list[dict[str, Any]]:
    from caixa.shell.identities import page_of

    if not box.master_path.exists():
        return []
    found: list[dict[str, Any]] = []
    with box.master(read_only=True) as master:
        db = master.connection
        others: dict[int, list[str]] = {}
        for person, value in db.execute("SELECT person_id, value FROM aliases WHERE kind = 'name'"):
            others.setdefault(int(person), []).append(str(value))
        from caixa.shell.identities import removed

        linked = {int(r[0]) for r in db.execute("SELECT DISTINCT person_id FROM item_people")}
        gone = removed(box, master)
        for person, name, kind in db.execute(
            "SELECT id, name, kind FROM people WHERE is_owner = 0 ORDER BY name"
        ):
            if int(person) in gone:
                continue
            page = quote(page_of(str(name)), safe=SAFE) if int(person) in linked else PEOPLE
            found.append({"n": str(name), "k": "identity", "h": page,
                          "s": str(kind).capitalize(), "a": others.get(int(person), [])})  # fmt: skip
        named = {fold(r["n"]) for r in found} | {fold(a) for r in found for a in r["a"]}
        try:
            from caixa.identities.tags import organized_tags

            tags: dict[str, list[str]] = {}
            for item, tag in db.execute("SELECT item_id, tag FROM document_tags ORDER BY tag"):
                tags.setdefault(str(item), []).append(str(tag))
            for item, written in organized_tags(master).items():  # the owner's, in file names
                spelled = {fold(t): t for t in written}  # as the owner wrote them
                tags[item] = [spelled.get(fold(t), t) for t in tags.get(item, [])] + [
                    t for t in written if fold(t) not in {fold(t) for t in tags.get(item, [])}
                ]
            tags = {item: [t for t in found_tags if fold(t) not in named]
                    for item, found_tags in tags.items()}  # fmt: skip
            documents = db.execute(
                "SELECT d.item_id, d.title, d.original_filename, d.date, a.name, i.file_path "
                "FROM documents d JOIN items i ON i.id = d.item_id "
                "LEFT JOIN authors a ON a.id = d.author_id ORDER BY d.date, d.title"
            ).fetchall()
        except sqlite3.Error:  # an older database
            return found
    counts: dict[str, int] = {}
    shown: dict[str, str] = {}  # a tag as first written, by its folded form
    for item, title, original, date, author, path in documents:
        if not path:
            continue
        line = " · ".join(str(part) for part in (str(date or "")[:4], author) if part)
        found.append({"n": str(title or original), "k": "document", "h": quote(str(path), safe=SAFE),
                      "s": line, "a": tags.get(str(item), [])})  # fmt: skip
        for tag in tags.get(str(item), []):
            key = fold(tag)
            shown.setdefault(key, tag)
            counts[key] = counts.get(key, 0) + 1
    found += [{"n": shown[key], "k": "tag", "h": PDF, "s": _plural(n, "document", "documents"),
               "a": []} for key, n in sorted(counts.items())]  # fmt: skip
    return found


def _groups(box: Any) -> list[dict[str, Any]]:
    from caixa.shell import chattr_lists

    return [
        {"n": str(g["title"]), "k": "group", "h": quote(str(g["path"]), safe=SAFE),
         "s": _plural(int(g.get("items") or 0), "item", "items"), "a": []}
        for g in (chattr_lists.load(box) or {}).get("groups", [])
    ]  # fmt: skip


def rows(box: Any) -> list[dict[str, Any]]:
    """Every row of the find index."""
    return _master_rows(box) + _groups(box)


def data(box: Any) -> dict[str, list[Any]]:
    """The find index's lists by letter, and the manifest naming each letter's pieces (the names
    `caixa.shell.data.pieces` gives them, as `draw_shell` writes them)."""
    by_letter: dict[str, list[dict[str, Any]]] = {}
    for row in rows(box):
        for found in sorted(_letters(row)):
            by_letter.setdefault(found, []).append(row)
    lists: dict[str, list[Any]] = {}
    manifest = []
    for found in sorted(by_letter):
        key = f"find-{found}"
        lists[key] = by_letter[found]
        manifest.append({"l": found, "p": [f"{FOLDER}/{name}" for name, _ in pieces(key, lists[key])]})
    lists["find"] = manifest
    return lists


def count(box: Any) -> int:
    return 0


__all__ = ["count", "data", "letter", "rows"]
