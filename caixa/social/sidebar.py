"""The left bar's Social section (Social, R7, D11), from what the box holds.

    Social ▸ Facebook ▸ Posts, Photos ▸ each album, Videos, Friends
             Instagram ▸ Posts, Photos ▸ Posts, Stories, Archived, Profile pictures, Videos, Followers

Each platform links to its dashboard and appears once something of it is imported; an entry with
nothing in it is left out. An album is named by its folder (two Facebook albums of one name are
told apart there by their year). The links are relative to the box, as Chattr's slot for links
takes them (`chattr.pages.render_index`).
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any

from caixa.box import Box
from caixa.social.filing import PLATFORM_NAMES, platform_folder

GROUP = "Social"
#: What a platform's people are called in its entry, and its page.
PEOPLE = {"facebook": ("Friends", "Friends.html"), "instagram": ("Followers", "Followers.html")}
#: The order Instagram's own albums are listed in (Facebook's are listed by name).
_KINDS = {"posts": 0, "stories": 1, "archived": 2, "profile": 3}


def _rows(box: Box, sql: str, *args: Any) -> list[Any]:
    if not box.master_path.exists():
        return []
    try:
        with box.master(read_only=True) as master:
            return master.connection.execute(sql, args).fetchall()
    except Exception:  # an older database, before the social tables
        return []


def platform_links(box: Box, platform: str) -> dict[str, Any] | None:
    """One platform's link and the links beneath it; None when nothing of it is in the box."""
    base = platform_folder(platform)
    counts = {str(r[0]): int(r[1]) for r in _rows(
        box, "SELECT i.type, COUNT(*) FROM items i WHERE i.collector = ? GROUP BY i.type", platform)}  # fmt: skip
    if not any(counts.values()):
        return None
    posts = int((_rows(box, "SELECT COUNT(*) FROM social_posts WHERE platform = ? AND kind NOT IN ('story', 'archived')",
                       platform) or [[0]])[0][0])  # fmt: skip
    albums = _rows(
        box,
        "SELECT a.id, a.folder, a.kind, COUNT(m.item_id) FROM social_albums a "
        "JOIN social_media m ON m.album_id = a.id AND m.kind = 'photo' WHERE a.platform = ? "
        "GROUP BY a.id ORDER BY a.folder COLLATE NOCASE",
        platform,
    )
    albums = sorted(albums, key=lambda r: (_KINDS.get(str(r[2]), 9) if platform == "instagram" else 0,
                                           str(r[1]).casefold()))  # fmt: skip
    beneath: list[dict[str, Any]] = []
    if posts:
        beneath.append({"label": "Posts", "href": f"{base}/Posts/Posts.html", "count": posts})
    if counts.get("photo"):
        beneath.append({
            "label": "Photos", "href": f"{base}/Photos/Photos.html", "count": counts["photo"],
            "key": f"social-{platform}-photos",
            "links": [{"label": PurePosixPath(str(r[1])).name, "href": f"{base}/Photos/Photos.html#album-{r[0]}",
                       "count": int(r[3])} for r in albums],
        })  # fmt: skip
    if counts.get("video"):
        beneath.append({"label": "Videos", "href": f"{base}/Videos/Videos.html", "count": counts["video"]})
    label, page = PEOPLE.get(platform, ("People", "People.html"))
    people = int((_rows(box, "SELECT COUNT(DISTINCT COALESCE(username, name)) FROM social_connections "
                             "WHERE platform = ?", platform) or [[0]])[0][0])  # fmt: skip
    if people:
        beneath.append({"label": label, "href": f"{base}/{page}", "count": people})
    return {
        "label": PLATFORM_NAMES.get(platform, platform.title()),
        "href": f"{base}/{PLATFORM_NAMES.get(platform, platform.title())}.html",
        "count": counts.get("post", 0), "key": f"social-{platform}", "links": beneath,
    }  # fmt: skip


def social_links(box: Box) -> list[dict[str, Any]]:
    """The Social group for the left bar, or none when no platform is in the box."""
    found = [link for link in (platform_links(box, p) for p in PLATFORM_NAMES) if link]
    return [{"group": GROUP, "links": found}] if found else []


__all__ = ["GROUP", "platform_links", "social_links"]
