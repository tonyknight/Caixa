"""Facebook and Instagram as sources of the box (Social, R8, D15): what the box's Dashboard says of
each platform imported (its card, its colour in the timeline, its row of the sources table, its part
of the totals), as Chattr's overview takes a source of the program's own (`chattr.pages._extra_source`)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional

from caixa.box import Box
from caixa.social.filing import PLATFORM_NAMES, platform_folder


def _plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def _local(stamp: str, offset: Optional[int]) -> datetime:
    return datetime.fromisoformat(stamp) + timedelta(minutes=offset or 0)


def source(box: Box, platform: str) -> Optional[dict[str, Any]]:
    """One platform as a source of the box; None when the box holds nothing of it."""
    if not box.master_path.exists():
        return None
    try:
        with box.master(read_only=True) as master:
            db = master.connection
            rows = db.execute(
                "SELECT type, timestamp_utc, tz_offset_minutes FROM items WHERE collector = ?", (platform,)
            ).fetchall()
            files = [str(r[0]) for r in db.execute(
                "SELECT path FROM social_media WHERE platform = ? AND path IS NOT NULL", (platform,))]  # fmt: skip
            posts = int(db.execute(
                "SELECT COUNT(*) FROM social_posts WHERE platform = ? AND kind NOT IN ('story', 'archived')",
                (platform,)).fetchone()[0])  # fmt: skip
    except Exception:  # an older database, before the social tables
        return None
    if not rows:
        return None
    months: dict[str, int] = {}
    days: list[str] = []
    kinds: dict[str, int] = {}
    for kind, stamp, offset in rows:
        moment = _local(str(stamp), offset)
        months[f"{moment:%Y-%m}"] = months.get(f"{moment:%Y-%m}", 0) + 1
        days.append(f"{moment:%Y-%m-%d}")
        kinds[str(kind)] = kinds.get(str(kind), 0) + 1
    size = sum((box.root / f).stat().st_size for f in files if (box.root / f).is_file())
    name = PLATFORM_NAMES.get(platform, platform.title())
    line = [_plural(posts, "post", "posts"), _plural(kinds.get("photo", 0), "picture", "pictures")]
    if kinds.get("video"):
        line.append(_plural(kinds["video"], "video", "videos"))
    return {
        "name": name, "slug": platform, "items": len(rows), "files": len(files), "bytes": size,
        "months": months, "first": min(days), "last": max(days), "line": " · ".join(line),
        "href": f"{platform_folder(platform)}/{name}.html",
    }  # fmt: skip


def sources(box: Box) -> list[dict[str, Any]]:
    """Every platform the box holds, as a source."""
    return [found for found in (source(box, p) for p in PLATFORM_NAMES) if found]


__all__ = ["source", "sources"]
