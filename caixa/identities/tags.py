"""Tags in the owner's file names as identities: `(2019-12-06) School play [Ana Costa].pdf`.

`sync_tags` runs before the document pages are drawn, after `authors.sync_authors`. For every
document with an organized name (D30), each of its tags:

- names an identity (by name or alias), or a found name that was matched to one: the document is
  linked to that identity as `named` (never to the owner, whose box it is), and a pending found name
  for it becomes `matched`;
- is a found name kept as a tag: nothing more;
- otherwise waits as a found name (`source` `filename_tag`), with its documents.

Most such tags are words (`[Banking]`), so they are listed by count and usually kept as tags; they
do not count among what **Needs you**, where only authors do. Since this runs before every draw, an
identity made or renamed later picks its documents up at the next update.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Optional

from caixa.identities import fold
from caixa.master import Master


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def organized_tags(master: Master) -> dict[str, list[str]]:
    """Every document with an organized name, and the tags its name holds."""
    from caixa.documents.organized import read_organized

    found: dict[str, list[str]] = {}
    for item, value in master.connection.execute(
        "SELECT item_id, value FROM document_fields WHERE field = 'organized' "
        "AND value IS NOT NULL ORDER BY item_id"
    ):
        name = read_organized(str(value))
        if name is not None and name.tags:
            found[str(item)] = list(name.tags)
    return found


def _found(master: Master, tag: str) -> Optional[tuple[int, str, Optional[int]]]:
    row = master.connection.execute(
        "SELECT id, status, person_id FROM found_names "
        "WHERE source = 'filename_tag' AND normalized = ?",
        (fold(tag),),
    ).fetchone()
    return (int(row[0]), str(row[1]), row[2]) if row else None


def sync_tags(master: Master) -> dict[str, set[int]]:
    """Link documents to the identities their tags name, and let the other tags wait (see the
    module text). Returns `{item_id: {identity}}`, the `named` links wanted."""
    from caixa.documents.people import _names, match

    db = master.connection
    by_item = organized_tags(master)
    if not by_item:
        return {}
    owner = master.owner_id()
    names = _names(master)
    found_map: dict[str, tuple[int, str, Optional[int]]] = {
        str(norm): (int(fid), str(status), int(pid) if pid is not None else None)
        for fid, norm, status, pid in db.execute(
            "SELECT id, normalized, status, person_id FROM found_names WHERE source = 'filename_tag'"
        )
    }
    named: dict[str, set[int]] = defaultdict(set)
    for item, tags in by_item.items():
        for tag in tags:
            key = fold(tag)
            found = found_map.get(key)
            if found is not None and found[1] == "tag":
                continue
            person: Optional[int] = None
            if found is not None and found[1] == "matched" and found[2] is not None:
                person = int(found[2])
            if person is None:
                person = match(master, tag, names=names)
            if person is not None:
                if person != owner:
                    named[item].add(person)
                if found is not None and found[1] == "pending":
                    db.execute(
                        "UPDATE found_names SET status = 'matched', person_id = ?, decided_at = ? "
                        "WHERE id = ?",
                        (person, _now(), found[0]),
                    )
                    found_map[key] = (found[0], "matched", person)
                continue
            if found is None:  # (another drawing may have added it meanwhile: then that one is it)
                db.execute(
                    "INSERT OR IGNORE INTO found_names (name, normalized, source, created_at) "
                    "VALUES (?, ?, 'filename_tag', ?)",
                    (tag, key, _now()),
                )
                (number,) = db.execute(
                    "SELECT id FROM found_names WHERE source = 'filename_tag' AND normalized = ?",
                    (key,),
                ).fetchone()
                found = (int(number), "pending", None)
                found_map[key] = found
            db.execute(
                "INSERT OR IGNORE INTO found_name_items (found_name_id, item_id, role) "
                "VALUES (?, ?, 'named')",
                (found[0], item),
            )
    return named


__all__ = ["organized_tags", "sync_tags"]
