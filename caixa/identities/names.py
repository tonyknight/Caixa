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

A name in the box's photos (source `photo_person`, `caixa.photos.people`), or one that a home video has written
in a field for people (`video_tag`, `caixa.video.people`), is an identity already. It waits here only while that
identity is nowhere but in the photos and videos, has a name close to another's, and nobody has said whether
they are one person (`close_in_media`): matched, it is merged into the other; made **new** under its own name,
both stay. A tag that stands only in the names of home videos may be anything, so it waits as any other found
name does: kept as a **tag**, it is a subject (Istanbul/QVideo, D33).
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
#: The same of the box's home videos (`caixa.video.people`).
VIDEOS = "video_tag"
MEDIA = (PHOTOS, VIDEOS)
_MEDIA = f"({', '.join(repr(one) for one in MEDIA)})"  # (for a query)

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


def only_in_media(master: Master) -> set[int]:
    """The identities made for a name in the photos or videos that nothing else in the box speaks of, and
    nobody has touched but to sort them."""
    return {
        int(row[0])
        for row in master.connection.execute(
            "SELECT p.id FROM people p WHERE p.is_owner = 0 "
            f"AND p.id IN (SELECT person_id FROM found_names WHERE source IN {_MEDIA}) "
            f"AND p.id NOT IN (SELECT person_id FROM found_names WHERE source NOT IN {_MEDIA} AND person_id IS NOT NULL) "
            f"AND p.id NOT IN (SELECT person_id FROM aliases WHERE source = 'human' OR COALESCE(service, '') NOT IN {_MEDIA}) "
            "AND p.id NOT IN (SELECT person_id FROM authors WHERE person_id IS NOT NULL) "
            "AND p.id NOT IN (SELECT home_person_id FROM mail_threads WHERE home_person_id IS NOT NULL) "
            "AND NOT EXISTS (SELECT 1 FROM item_people ip JOIN items i ON i.id = ip.item_id "
            "WHERE ip.person_id = p.id AND i.type != 'note')"  # (that a note has their name says nothing of them)
        )
    }


def _smaller(name: str) -> tuple[int, int, str]:
    """Of two close names, the one that asks: the one with fewer words, then the shorter."""
    words = _words(name)
    return len(words), sum(map(len, words)), " ".join(words)


def close_in_media(master: Master) -> dict[int, dict[int, bool]]:
    """The names in the photos and videos to ask about (Phase1-QfotoIntegration, D10): each became an identity by
    itself, nobody has said anything about it, and its name is close to another identity's. For each (by
    its found name), those identities, and whether they share every word of the shorter name (else words
    only begin alike). Of two such names only the smaller asks, and once it was answered the other does not
    ask instead. A name that is in the photos and in the videos asks once."""
    made = only_in_media(master)
    asked: set[tuple[int, str]] = set()
    asking = []
    for row in master.connection.execute(
        "SELECT id, person_id, name, normalized FROM found_names "
        f"WHERE source IN {_MEDIA} AND status = 'matched' AND decided_at IS NULL ORDER BY source, id"
    ).fetchall() if made else ():  # fmt: skip
        its = (int(row["person_id"]), str(row["normalized"]))
        if its[0] in made and its not in asked:
            asked.add(its)
            asking.append((int(row["id"]), its[0], str(row["name"])))
    if not asking:
        return {}
    called: dict[int, str] = {}
    names: list[tuple[int, list[str]]] = []  # each name of each identity, in words
    for person in master.people():
        called[person.id] = person.name
        names.append((person.id, _without_suffix(person.name)[0]))
    answered: set[int] = set()
    for alias in master.aliases():
        if alias.kind != "name" or alias.person_id not in called:
            continue
        if alias.service in MEDIA and alias.source == "human":  # the owner said whose this one is
            if fold(alias.value) == fold(called[alias.person_id]):
                answered.add(alias.person_id)
            continue
        names.append((alias.person_id, _without_suffix(alias.value)[0]))
    whole: dict[str, set[int]] = defaultdict(set)
    begins: dict[str, set[int]] = defaultdict(set)
    for number, (_, words) in enumerate(names):
        for word in words:
            whole[word].add(number)
            for end in range(1, len(word) + 1):
                begins[word[:end]].add(number)
    found: dict[int, dict[int, bool]] = {}
    for found_id, own, name in asking:
        mine = _without_suffix(name)[0]
        if not mine:
            continue
        # Those that every word of this name begins a word of; and those with a word this name begins with.
        near = set.intersection(*(begins.get(word, set()) for word in mine))
        near |= {n for word in mine for end in range(1, len(word) + 1) for n in whole.get(word[:end], ())}
        close: dict[int, bool] = {}
        for number in near:
            person_id, theirs = names[number]
            if person_id == own or not (_close(mine, theirs) or _close(theirs, mine)):
                continue
            if person_id in made | answered and _smaller(called[person_id]) < _smaller(name):
                continue
            shorter, longer = sorted((mine, theirs), key=len)
            close[person_id] = close.get(person_id, False) or set(shorter) <= set(longer)
        if close:
            found[found_id] = close
    return found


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

    def closest(self, people: dict[int, bool]) -> dict[str, Any]:
        """Of the identities close to a name in the photos or videos (`close_in_media`): one that shares whole words
        before one that only begins alike, then the one with the most items."""
        whole = [one for one, same in people.items() if same]
        return self._offer(next(i for i in self.by_items if i["id"] in (whole or people)), "close to it")

    def best(self, found_id: int, name: str, source: str) -> Optional[dict[str, Any]]:
        allow_owner = source in ("author", VIDEOS)  # (the owner is in home videos as others are)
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
    close = close_in_media(master) if source in (None, *MEDIA) else {}
    if status == "pending":  # (a name in the photos has its identity, and waits when that is close to another)
        sql += f" AND (f.status = ? OR f.id IN ({', '.join(str(number) for number in close)}))"
        params.append(status)
    elif status:
        sql += " AND f.status = ?"
        params.append(status)
    sql += " GROUP BY f.id ORDER BY items DESC, f.name COLLATE NOCASE"
    rows = master.connection.execute(sql, params).fetchall()
    if not rows:
        return []
    any_pending = any(row["status"] == "pending" or int(row["id"]) in close for row in rows)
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
        fid = int(row["id"])
        if fid in close and matcher is not None:
            found.append({
                "id": fid, "name": str(row["name"]), "source": str(row["source"]), "status": "pending", "items": 0,
                "person_id": None, "person": None, "best": matcher.closest(close[fid]), "identity": True,
                "first_document": None,
            })  # fmt: skip
            continue
        pending = row["status"] == "pending"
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
        "SELECT id, name, source, status, person_id, decided_at FROM found_names WHERE id = ?", (found_id,)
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
    if source in MEDIA:
        _match_media(master, row, person_id)
        return []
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


def _match_media(master: Master, row: Any, person_id: int) -> None:
    """A name in the photos or videos is this identity's: the identity made for it alone goes into this one. The
    name is among theirs as one the owner gave, so the box remembers it after a reset (`caixa.owner`). Where the
    same name was the same identity's in the other of the two, that is decided with it."""
    own = row["person_id"]
    if own is not None and own != person_id and int(own) in only_in_media(master):
        master.merge_people(int(own), person_id)
    same = [(int(row["id"]), str(row["source"]))]
    if own is not None:
        same += [
            (int(other["id"]), str(other["source"]))
            for other in master.connection.execute(
                f"SELECT id, source FROM found_names WHERE source IN {_MEDIA} AND id <> ? AND person_id IN (?, ?) "
                "AND decided_at IS NULL AND normalized = ?",
                (row["id"], own, person_id, fold(str(row["name"]))),
            )
        ]
    now = _now()
    for number, source in same:
        alias = master.add_alias(person_id, str(row["name"]), "name", service=source, move=True)
        master.connection.execute("UPDATE aliases SET source = 'human' WHERE id = ?", (alias,))
        master.connection.execute(
            "UPDATE found_names SET status = 'matched', person_id = ?, decided_at = ? WHERE id = ?",
            (person_id, now, number),
        )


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
    if row["source"] in MEDIA and row["decided_at"]:  # (what was decided with it)
        for (other,) in db.execute(
            f"SELECT id FROM found_names WHERE source IN {_MEDIA} AND source <> ? AND decided_at = ? AND normalized = ?",
            (row["source"], row["decided_at"], fold(str(row["name"]))),
        ).fetchall():
            db.execute("UPDATE found_names SET decided_at = NULL WHERE id = ?", (other,))
            decide_undo(master, int(other))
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
    row = _row(master, found_id)
    if row["status"] == "matched":
        alone = row["source"] in MEDIA and row["person_id"] in only_in_media(master)
        decide_undo(master, found_id)
        if alone and not master.connection.execute(  # (it was an identity for this name only)
            "SELECT 1 FROM found_names WHERE person_id = ?", (row["person_id"],)
        ).fetchone():
            master.delete_person(int(row["person_id"]))
    master.connection.execute(
        "UPDATE found_names SET status = 'tag', person_id = NULL, decided_at = ? WHERE id = ?",
        (_now(), found_id),
    )


__all__ = [
    "CONNECTIONS", "MEDIA", "PHOTOS", "SUFFIXES", "VIDEOS", "close_in_media", "decide_match", "decide_new", "decide_tag", "decide_undo",
    "list_names", "only_in_media",
]  # fmt: skip
