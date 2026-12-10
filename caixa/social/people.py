"""People in a social export (Social, R6, D16, D17).

Friends, removed friends, followers and following, and the people tagged in posts, are **found
names**, as the names a PDF import finds are: a connection's name is one of source `friend` or
`follower` (they wait in the platform's Friends and Followers views, not in Names to match); a tagged
person is one of source `photo_tag`, linked to the post. Each is matched by itself only when it is the
same name as an identity, or among its names, or the same username as one it is known by: the Names
to match rule, nothing guessed (`caixa.identities.names`). The owner matches the others by hand, or
drags one onto a category to make it an identity there; a name never becomes an identity by itself.

An identity matched to a tag is linked to the post and its pictures (`item_people`, role
`depicted`). `link` recomputes those links from the decisions as they stand, so an undone match
takes its links away.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from caixa.box import Box
from caixa.identities import fold
from caixa.master import Master
from caixa.social.model import Export
from caixa.social.store import item_id

#: The found-name source for each kind of connection.
SOURCES = {"friend": "friend", "removed_friend": "friend", "follower": "follower", "following": "follower"}
#: The collectors whose items are social.
PLATFORMS = ("facebook", "instagram")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _found(master: Master, name: str, source: str) -> int:
    db = master.connection
    db.execute(
        "INSERT OR IGNORE INTO found_names (name, normalized, source, created_at) VALUES (?, ?, ?, ?)",
        (name, fold(name), source, _now()),
    )
    (number,) = db.execute(
        "SELECT id FROM found_names WHERE source = ? AND normalized = ?", (source, fold(name))
    ).fetchone()
    return int(number)


def record(master: Master, export: Export) -> None:
    """Make found names of the export's connections and tags (once: a name found again keeps the
    owner's decision about it)."""
    db = master.connection
    for connection in export.connections:
        found = _found(master, connection.name, SOURCES[connection.relation])
        db.execute(
            "UPDATE social_connections SET found_name_id = ? WHERE platform = ? AND relation = ? AND name = ?",
            (found, connection.platform, connection.relation, connection.name),
        )
    for post in export.posts:
        identity = item_id(export.platform, "post", post.source_id)
        for name in post.tags:
            db.execute(
                "INSERT OR IGNORE INTO found_name_items (found_name_id, item_id, role) VALUES (?, ?, 'depicted')",
                (_found(master, name, "photo_tag"), identity),
            )


def link(master: Master) -> int:
    """Link each identity matched to a tag with the posts it is tagged in and their pictures, as the
    decisions stand now; returns how many links there are."""
    db = master.connection
    marks = ", ".join("?" for _ in PLATFORMS)
    db.execute(
        f"DELETE FROM item_people WHERE role = 'depicted' AND item_id IN "
        f"(SELECT id FROM items WHERE collector IN ({marks}))",
        PLATFORMS,
    )
    db.execute(
        "INSERT OR IGNORE INTO item_people (item_id, person_id, role) "
        "SELECT fi.item_id, f.person_id, 'depicted' FROM found_name_items fi "
        "JOIN found_names f ON f.id = fi.found_name_id "
        "JOIN social_posts sp ON sp.item_id = fi.item_id "
        "WHERE f.source = 'photo_tag' AND f.status = 'matched' AND f.person_id IS NOT NULL"
    )
    db.execute(
        "INSERT OR IGNORE INTO item_people (item_id, person_id, role) "
        "SELECT pm.media_item_id, ip.person_id, 'depicted' FROM item_people ip "
        "JOIN social_post_media pm ON pm.post_item_id = ip.item_id WHERE ip.role = 'depicted'"
    )
    (count,) = db.execute(
        f"SELECT COUNT(*) FROM item_people WHERE role = 'depicted' AND item_id IN "
        f"(SELECT id FROM items WHERE collector IN ({marks}))",
        PLATFORMS,
    ).fetchone()
    return int(count)


def match(box: Box, master: Master) -> list[int]:
    """Match the waiting friends, followers and tags that have a sure match; their ids."""
    from caixa.identities.names import match_sure

    matched: list[int] = []
    for source in ("friend", "follower", "photo_tag"):
        ids, _ = match_sure(box, master, source)
        matched += ids
    return matched


def make_identity(box: Box, master: Master, found_id: int, kind: str = "person", name: Optional[str] = None,
                  category: Optional[str] = None, subcategory: Optional[int] = None) -> list[tuple[str, str]]:  # fmt: skip
    """Make an identity of a found name (as Names to match does) and, when a tile was dragged onto a
    category, put it there (and in the subcategory); returns the files moved."""
    from caixa.identities.names import decide_new

    moves = decide_new(box, master, found_id, kind, name)
    if category is not None:
        (person,) = master.connection.execute("SELECT person_id FROM found_names WHERE id = ?", (found_id,)).fetchone()
        master.set_category([int(person)], category, subcategory)
    return moves


def person_links(box: Box) -> dict[str, list[dict[str, object]]]:
    """For Chattr's person pages: `{identity's name: [{group, source, links: [{label, href, note,
    date}]}]}`, one group per platform, the posts the identity is tagged in, newest first, each
    linking to the post on its Posts page (hrefs relative to the box)."""
    from datetime import timedelta
    from datetime import timezone as zones

    from caixa.social.filing import PLATFORM_NAMES, platform_folder

    if not box.master_path.exists():
        return {}
    try:
        with box.master(read_only=True) as master:
            rows = master.connection.execute(
                "SELECT pe.name, sp.platform, sp.source_id, i.text, i.timestamp_utc, i.tz_offset_minutes, sp.place "
                "FROM item_people ip JOIN social_posts sp ON sp.item_id = ip.item_id JOIN items i ON i.id = ip.item_id "
                "JOIN people pe ON pe.id = ip.person_id WHERE ip.role = 'depicted' AND sp.kind NOT IN ('story', 'archived') "
                "AND pe.is_owner = 0 ORDER BY i.timestamp_utc DESC"
            ).fetchall()
    except Exception:  # an older database, before the social tables
        return {}
    found: dict[str, dict[str, list[dict[str, object]]]] = {}
    for name, platform, source_id, text, stamp, offset, place in rows:
        moment = datetime.fromisoformat(str(stamp)).astimezone(zones(timedelta(minutes=offset or 0)))
        label = " ".join(str(text).split()) if text else (str(place) if place else f"{moment:%d %B %Y}")
        found.setdefault(str(name), {}).setdefault(str(platform), []).append({
            "label": label if len(label) <= 90 else label[:89].rstrip() + "…",
            "href": f"{platform_folder(str(platform))}/Posts/Posts.html#post-{source_id}",
            "note": "tagged", "date": f"{moment:%Y-%m-%d}",
        })  # fmt: skip
    return {
        name: [{"group": f"Social: {PLATFORM_NAMES.get(p, p.title())}", "source": PLATFORM_NAMES.get(p, p.title()),
                "links": links} for p, links in platforms.items()]
        for name, platforms in found.items()
    }  # fmt: skip


__all__ = ["link", "make_identity", "match", "person_links", "record"]
