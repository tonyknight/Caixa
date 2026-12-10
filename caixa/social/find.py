"""Social posts and albums in the box's find box (Social, R12): a row for each post, by its caption
(or, with none, its place and date), linking to the post on its Posts page, with the people tagged in
it as other words it is found by; and a row for each album, linking to it on its Photos page."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote

from caixa.box import Box
from caixa.social.filing import PLATFORM_NAMES, platform_folder

#: How much of a caption a row shows.
LONGEST = 90
_SAFE = "/()#"


def _short(text: str) -> str:
    line = " ".join(text.split())
    return line if len(line) <= LONGEST else line[: LONGEST - 1].rstrip() + "…"


def rows(box: Box) -> list[dict[str, Any]]:
    """The find box's rows for the box's social posts and albums (none before a social import)."""
    if not box.master_path.exists():
        return []
    try:
        with box.master(read_only=True) as master:
            db = master.connection
            posts = db.execute(
                "SELECT p.platform, p.source_id, p.place, p.metadata, i.text, i.timestamp_utc, i.tz_offset_minutes "
                "FROM social_posts p JOIN items i ON i.id = p.item_id WHERE p.kind NOT IN ('story', 'archived') "
                "ORDER BY i.timestamp_utc DESC"
            ).fetchall()
            albums = db.execute(
                "SELECT a.platform, a.id, a.folder, COUNT(m.item_id) FROM social_albums a "
                "JOIN social_media m ON m.album_id = a.id AND m.kind = 'photo' GROUP BY a.id"
            ).fetchall()
    except Exception:  # an older database, before the social tables
        return []
    found: list[dict[str, Any]] = []
    for platform, source_id, place, metadata, text, stamp, offset in posts:
        moment = datetime.fromisoformat(str(stamp)).astimezone(timezone(timedelta(minutes=offset or 0)))
        name = PLATFORM_NAMES.get(str(platform), str(platform).title())
        title = _short(str(text)) if text else " · ".join(x for x in (place, f"{moment:%d %B %Y}") if x)
        tags = [str(t) for t in json.loads(metadata or "{}").get("tags") or []]
        found.append({
            "n": title, "k": "post",
            "h": quote(f"{platform_folder(str(platform))}/Posts/Posts.html", safe=_SAFE) + f"#post-{source_id}",
            "s": " · ".join(x for x in (name, str(moment.year), place) if x), "a": tags,
        })  # fmt: skip
    for platform, album_id, folder, count in albums:
        name = PLATFORM_NAMES.get(str(platform), str(platform).title())
        found.append({
            "n": PurePosixPath(str(folder)).name, "k": "album",
            "h": quote(f"{platform_folder(str(platform))}/Photos/Photos.html", safe=_SAFE) + f"#album-{album_id}",
            "s": f"{name} album · {count:,} picture{'' if count == 1 else 's'}", "a": [],
        })  # fmt: skip
    return found


__all__ = ["rows"]
