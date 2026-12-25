"""Found names: the names an import found that could be identities, their best matches, and the
owner's decisions (InterfaceUpdates R10).

`list_names` gives each found name with how many items it came from and its **best match**, the
first of these that applies:

1. an identity with the same name, or that name among its names (aliases), case, spacing and
   accents aside: "the same name";
2. the same once a company suffix (SA, Lda, Ltd, Inc, …) is taken off either side: "the same name
   without “SA”";
3. every word of one begins a word of the other (`Banco Atl` and `Banco Atlântico`, `Ana` and
   `Ana Costa`): "close to it";
4. for a document's author only: the identity linked most often to the same items: "with it on 3
   items". Any other name (a handle, a tag) is matched by its name alone and, with no match, waits.

Among several, the identity with the most items is offered. The owner is never offered for a tag
(every document in the box is theirs). The decisions: **match** to an identity, make a **new**
identity of the name, keep it as a **tag**, or **undo** a decision. A decision is kept in
`found_names`, so later imports apply it by themselves.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Optional

from caixa.box import Box
from caixa.identities import KINDS, fold
from caixa.master import Master

#: Names a social export found among the owner's connections: listed in the platform's own Friends
#: and Followers views, not in Names to match (Social, D16).
CONNECTIONS = ("friend", "follower")
#: The service a matched name is kept under, as one of the identity's names (or usernames).
_SERVICE = {"friend": "facebook", "follower": "instagram"}

#: Names of people in the box's photos (`caixa.photos.people`): the source of the found name, and the
#: service it is kept under as one of the identity's names.
PHOTOS = "photo_person"

#: Company suffixes set aside when comparing names, folded and without dots.
SUFFIXES = {"sa", "lda", "ltd", "ltda", "inc", "llc", "na", "gmbh", "plc", "co", "corp"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _words(name: str) -> list[str]:
    return fold(name).replace(".", "").replace(",", " ").split()


def _without_suffix(name: str) -> tuple[list[str], Optional[str]]:
    """The words of a name without its trailing company suffix, and the suffix as written."""
    words, written = _words(name), name.replace(",", " ").split()
    if len(words) > 1 and words[-1] in SUFFIXES:
        return words[:-1], written[-1] if written else None
    return words, None


def _close(one: list[str], other: list[str]) -> bool:
    short, long = (one, other) if len(one) <= len(other) else (other, one)
    return bool(short) and all(any(w.startswith(s) for w in long) for s in short)


def only_in_photos(master: Master) -> set[int]:
    """The identities made for a name in the photos that nothing else in the box speaks of, and nobody
    has touched but to sort them."""
    return {
        int(row[0])
        for row in master.connection.execute(
            "SELECT p.id FROM people p WHERE p.is_owner = 0 "
            "AND p.id IN (SELECT person_id FROM found_names WHERE source = ?1) "
            "AND p.id NOT IN (SELECT person_id FROM found_names WHERE source <> ?1 AND person_id IS NOT NULL) "
            "AND p.id NOT IN (SELECT person_id FROM aliases WHERE source = 'human' OR service IS NOT ?1) "
            "AND p.id NOT IN (SELECT person_id FROM authors WHERE person_id IS NOT NULL) "
            "AND p.id NOT IN (SELECT home_person_id FROM mail_threads WHERE home_person_id IS NOT NULL) "
            "AND NOT EXISTS (SELECT 1 FROM item_people i WHERE i.person_id = p.id)",
            (PHOTOS,),
        )
    }


def _identities(master: Master) -> list[dict[str, Any]]:
    db = master.connection
    items = Counter(
        {int(r[0]): int(r[1]) for r in db.execute(
            "SELECT person_id, COUNT(DISTINCT item_id) FROM item_people GROUP BY person_id"
        )}  # fmt: skip
    )
    by_person_names: dict[int, list[str]] = defaultdict(list)
    by_person_usernames: dict[int, list[str]] = defaultdict(list)
    for person_id, kind, value in db.execute(
        "SELECT person_id, kind, value FROM aliases WHERE kind IN ('name', 'username')"
    ):
        pid = int(person_id)
        if kind == "name":
            by_person_names[pid].append(str(value))
        else:
            by_person_usernames[pid].append(str(value).lstrip("@").casefold())
    found = []
    for row in db.execute("SELECT id, name, kind, is_owner FROM people"):
        pid = int(row["id"])
        names = [str(row["name"]), *by_person_names.get(pid, ())]
        found.append({
            "id": pid, "name": str(row["name"]), "kind": str(row["kind"]),
            "owner": bool(row["is_owner"]),
            "names": names,
            "folded": [fold(n) for n in names],
            "bare": [_without_suffix(n) for n in names],
            "usernames": set(by_person_usernames.get(pid, ())),
            "items": items[pid],
        })  # fmt: skip
    return found


class _Matcher:
    """Pre-sorted, pre-indexed identity matcher built once per `list_names` call."""

    def __init__(self, identities: list[dict[str, Any]], shared: dict[int, Counter[int]]) -> None:
        self.by_items = sorted(identities, key=lambda i: (-i["items"], i["name"].casefold()))
        self.by_id = {i["id"]: i for i in self.by_items}
        self.shared = shared
        self.exact_all: dict[str, dict[str, Any]] = {}
        self.exact_no_owner: dict[str, dict[str, Any]] = {}
        self.user_all: dict[str, dict[str, Any]] = {}
        self.user_no_owner: dict[str, dict[str, Any]] = {}
        self.bare_any_all: dict[tuple[str, ...], tuple[dict[str, Any], Optional[str]]] = {}
        self.bare_any_no_owner: dict[tuple[str, ...], tuple[dict[str, Any], Optional[str]]] = {}
        self.bare_suffix_all: dict[tuple[str, ...], tuple[dict[str, Any], str]] = {}
        self.bare_suffix_no_owner: dict[tuple[str, ...], tuple[dict[str, Any], str]] = {}

        for identity in self.by_items:
            owner = bool(identity["owner"])
            for key in identity["folded"]:
                self.exact_all.setdefault(key, identity)
                if not owner:
                    self.exact_no_owner.setdefault(key, identity)
            for uname in identity["usernames"]:
                self.user_all.setdefault(uname, identity)
                if not owner:
                    self.user_no_owner.setdefault(uname, identity)
            for words, their_suffix in identity["bare"]:
                bkey = tuple(words)
                self.bare_any_all.setdefault(bkey, (identity, their_suffix))
                if not owner:
                    self.bare_any_no_owner.setdefault(bkey, (identity, their_suffix))
                if their_suffix:
                    self.bare_suffix_all.setdefault(bkey, (identity, their_suffix))
                    if not owner:
                        self.bare_suffix_no_owner.setdefault(bkey, (identity, their_suffix))

    @staticmethod
    def _offer(identity: dict[str, Any], reason: str) -> dict[str, Any]:
        # `sure`: the same name, or the same without a company suffix (what Match all may match)
        return {
            "person_id": identity["id"],
            "name": identity["name"],
            "kind": identity["kind"],
            "reason": reason,
            "sure": reason.startswith("the same name"),
        }

    def best(self, found_id: int, name: str, source: str) -> Optional[dict[str, Any]]:
        allow_owner = source == "author"
        key = fold(name)
        exact = (self.exact_all if allow_owner else self.exact_no_owner).get(key)
        if exact is not None:
            return self._offer(exact, "the same name")
        handle = name.strip().lstrip("@").casefold()
        if handle and " " not in handle:  # (an Instagram follower or tag is a username)
            matched_user = (self.user_all if allow_owner else self.user_no_owner).get(handle)
            if matched_user is not None:
                return self._offer(matched_user, "the same name (username)")
        bare, suffix = _without_suffix(name)
        bkey = tuple(bare)
        if suffix:
            pair = (self.bare_any_all if allow_owner else self.bare_any_no_owner).get(bkey)
            if pair is not None:
                return self._offer(pair[0], f"the same name without “{suffix}”")
        else:
            spair = (self.bare_suffix_all if allow_owner else self.bare_suffix_no_owner).get(bkey)
            if spair is not None:
                return self._offer(spair[0], f"the same name without “{spair[1]}”")
        for identity in self.by_items:
            if not allow_owner and identity["owner"]:
                continue
            if any(_close(bare, theirs) for theirs, _ in identity["bare"]):
                return self._offer(identity, "close to it")
        if source != "author":  # (a handle or a tag is matched by its name alone, never by who shares its items)
            return None
        together = self.shared.get(found_id)
        if not together:
            return None
        for person, count in together.most_common():
            matched = self.by_id.get(person)
            if matched is not None:
                return self._offer(matched, f"with it on {count} item{'' if count == 1 else 's'}")
        return None


def _shared_items(master: Master, found_id: Optional[int] = None) -> dict[int, Counter[int]]:
    sql = (
        "SELECT f.found_name_id, ip.person_id, COUNT(*) AS items "
        "FROM found_name_items f "
        "JOIN found_names fn ON fn.id = f.found_name_id "
        "JOIN item_people ip ON ip.item_id = f.item_id "
        "WHERE fn.status = 'pending' AND fn.source = 'author'"
    )
    params: list[Any] = []
    if found_id is not None:
        sql += " AND fn.id = ?"
        params.append(int(found_id))
    sql += " GROUP BY f.found_name_id, ip.person_id"
    found: dict[int, Counter[int]] = defaultdict(Counter)
    for fid, pid, count in master.connection.execute(sql, params):
        found[int(fid)][int(pid)] = int(count)
    return found


def _first_documents(master: Master) -> dict[int, dict[str, Any]]:
    """For each found name, the first document it came from (the earliest by date, undated last): what
    the owner opens to see what the name is about before matching it."""
    try:
        rows = master.connection.execute(
            "SELECT fi.found_name_id, d.title, d.original_filename, d.date, i.file_path "
            "FROM found_name_items fi JOIN documents d ON d.item_id = fi.item_id "
            "JOIN items i ON i.id = d.item_id WHERE i.file_path IS NOT NULL "
            "ORDER BY fi.found_name_id, d.date IS NULL, d.date, d.title, i.file_path"
        ).fetchall()
    except Exception:  # an older database, before documents
        return {}
    first: dict[int, dict[str, Any]] = {}
    for found_id, title, original, date, path in rows:
        first.setdefault(int(found_id), {
            "title": str(title or original or path), "date": str(date) if date else "",
            "file_path": str(path),
        })  # fmt: skip
    return first


def list_names(
    master: Master,
    source: Optional[str] = None,
    status: Optional[str] = "pending",
    found_id: Optional[int] = None,
) -> list[dict[str, Any]]:
    """The found names (pending ones, unless `status` says otherwise; `None` for all), most items
    first, each with its best match (see the module text)."""
    sql = (
        "SELECT f.id, f.name, f.source, f.status, f.person_id, p.name AS person, "
        "COUNT(DISTINCT i.item_id) AS items FROM found_names f "
        "LEFT JOIN found_name_items i ON i.found_name_id = f.id "
        "LEFT JOIN people p ON p.id = f.person_id WHERE 1 = 1"
    )
    params: list[Any] = []
    if found_id is not None:
        sql += " AND f.id = ?"
        params.append(int(found_id))
    if source:
        sql += " AND f.source = ?"
        params.append(source)
    elif found_id is None:  # (friends and followers wait in their own views)
        sql += f" AND f.source NOT IN ({', '.join('?' for _ in CONNECTIONS)})"
        params += list(CONNECTIONS)
    if status:
        sql += " AND f.status = ?"
        params.append(status)
    sql += " GROUP BY f.id ORDER BY items DESC, f.name COLLATE NOCASE"
    rows = master.connection.execute(sql, params).fetchall()
    if not rows:
        return []
    any_pending = any(row["status"] == "pending" for row in rows)
    matcher = (
        _Matcher(
            _identities(master),
            _shared_items(master, found_id)
            if any(row["status"] == "pending" and row["source"] == "author" for row in rows)
            else {},
        )
        if any_pending
        else None
    )
    first = _first_documents(master)
    found = []
    for row in rows:
        pending = row["status"] == "pending"
        fid = int(row["id"])
        found.append({
            "id": fid, "name": str(row["name"]), "source": str(row["source"]),
            "status": str(row["status"]), "items": int(row["items"]),
            "person_id": row["person_id"], "person": row["person"],
            "best": matcher.best(fid, str(row["name"]), str(row["source"]))
            if pending and matcher is not None else None,
            "first_document": first.get(fid),
        })  # fmt: skip
    return found


def match_sure(
    box: Box, master: Master, source: Optional[str] = None, dry_run: bool = False
) -> tuple[list[int], list[tuple[str, str]]]:
    """Match every waiting name (of `source`, or of every source) whose best match is the same name,
    or the same without a company suffix: never a close one, never one found by shared items.
    Returns the names matched (their ids) and the files moved; with `dry_run`, the ids it would
    match and no change."""
    sure = [
        n for n in list_names(master, source=source)
        if n["best"] and n["best"]["sure"]  # fmt: skip
    ]
    if dry_run:
        return [int(n["id"]) for n in sure], []
    moves: list[tuple[str, str]] = []
    for n in sure:
        moves += decide_match(box, master, int(n["id"]), int(n["best"]["person_id"]))
    return [int(n["id"]) for n in sure], moves


def _row(master: Master, found_id: int) -> Any:
    row = master.connection.execute(
        "SELECT id, name, source, status, person_id FROM found_names WHERE id = ?", (found_id,)
    ).fetchone()
    if row is None:
        raise KeyError(found_id)
    return row


def decide_match(box: Box, master: Master, found_id: int, person_id: int) -> list[tuple[str, str]]:
    """Match a found name to an identity; returns the files moved (an author's, refiled)."""
    from caixa.identities import authors

    row = _row(master, found_id)
    if (
        master.connection.execute("SELECT 1 FROM people WHERE id = ?", (person_id,)).fetchone()
        is None
    ):
        raise KeyError(person_id)
    if row["source"] == "author":
        return authors.match(box, master, found_id, person_id)
    source = str(row["source"])
    kind = "username" if source == "follower" else "name"
    try:
        master.add_alias(person_id, str(row["name"]).lstrip("@") if kind == "username" else str(row["name"]),
                         kind, service=_SERVICE.get(source, source))  # fmt: skip
    except ValueError:  # the name is another identity's already: the match still stands
        pass
    master.connection.execute(
        "UPDATE found_names SET status = 'matched', person_id = ?, decided_at = ? WHERE id = ?",
        (person_id, _now(), found_id),
    )
    return []


def decide_new(
    box: Box, master: Master, found_id: int, kind: str, name: Optional[str] = None
) -> list[tuple[str, str]]:
    """Make a new identity of a found name (or of `name`, when the owner typed another), of this
    kind, and match the name to it."""
    if kind not in KINDS:
        raise ValueError(f"An identity is a {', '.join(KINDS[:-1])} or {KINDS[-1]}, not '{kind}'.")
    row = _row(master, found_id)
    wanted = " ".join(str(name).split()) if name is not None else ""
    if name is not None and not wanted:
        raise ValueError("An identity needs a name; the name was empty.")
    person = master.add_person(wanted or str(row["name"]))
    master.connection.execute("UPDATE people SET kind = ? WHERE id = ?", (kind, person))
    return decide_match(box, master, found_id, person)


def decide_undo(master: Master, found_id: int) -> None:
    """Put a decided name back to pending: an author loses the identity the match gave it, and
    the name stops being one of the identity's names. (Files stay where the match put them; an
    author whose name is now an identity's is linked to it again at the next draw.)"""
    from caixa.documents import records

    row = _row(master, found_id)
    db = master.connection
    person = row["person_id"]
    if person is not None:
        db.execute(
            "DELETE FROM aliases WHERE person_id = ? AND kind IN ('name', 'username') AND value = ? "
            "AND COALESCE(service, '') = ?",
            (person, str(row["name"]).lstrip("@") if row["source"] == "follower" else row["name"],
             _SERVICE.get(str(row["source"]), str(row["source"]))),
        )
        if row["source"] == "author":
            author = records.find_author(master, str(row["name"]))
            if author is not None:
                db.execute(
                    "UPDATE authors SET person_id = NULL WHERE id = ? AND person_id = ?",
                    (author, person),
                )
    db.execute(
        "UPDATE found_names SET status = 'pending', person_id = NULL, decided_at = NULL "
        "WHERE id = ?",
        (found_id,),
    )


def decide_tag(master: Master, found_id: int) -> None:
    """Keep a found name as a plain tag: no identity; it is not offered again."""
    if _row(master, found_id)["status"] == "matched":
        decide_undo(master, found_id)
    master.connection.execute(
        "UPDATE found_names SET status = 'tag', person_id = NULL, decided_at = ? WHERE id = ?",
        (_now(), found_id),
    )


__all__ = [
    "CONNECTIONS", "PHOTOS", "SUFFIXES", "decide_match", "decide_new", "decide_tag", "decide_undo",
    "list_names", "only_in_photos",
]  # fmt: skip
