"""The shape a platform's export is read into (Social, D18): posts, the pictures and videos they show,
albums, and the people the owner is connected to. Filing, the database, the pages and the people
work from this shape alone, so a later platform joins as one more reader.

Times are Unix seconds (UTC). Paths: `uri` is as the export names the file (relative to the export's
top folder), `path` where it is on disk now.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

#: Picture and video suffixes a post may show (`.avif` and `.heic` are pictures).
PICTURES = frozenset({".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".avif"})
VIDEOS = frozenset({".mp4", ".mov", ".m4v"})
#: Why a post was left out (D2), in the order a preview lists them.
LEFT_OUT = ("status", "link", "reshare", "other_profile")


def seconds(value: Any) -> Optional[int]:
    """A timestamp in Unix seconds, from seconds or milliseconds (over 10^12), a number or its
    text; None when there is none."""
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return None
    return number // 1000 if number > 10**12 else number


def _is_ip(key: str) -> bool:
    key = key.lower()
    return key in ("ip", "ip_address", "upload_ip") or key.endswith("_ip")


def without_ips(value: Any) -> Any:
    """The export's metadata with every IP address taken out (D2): keys such as `upload_ip`, and
    any entry left empty by it."""
    if isinstance(value, dict):
        return {k: without_ips(v) for k, v in value.items() if not _is_ip(str(k))}
    if isinstance(value, list):
        kept = [without_ips(v) for v in value]
        return [v for v, original in zip(kept, value) if v or not isinstance(original, dict)]
    return value


@dataclass
class Media:
    """A picture or a video in the export."""

    platform: str
    source_id: str  # the platform's id: the export file's name without its suffix
    uri: str
    path: Path
    kind: str  # photo or video
    created: Optional[int] = None  # the export's `creation_timestamp`
    title: str = ""
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    album: Optional[str] = None  # the album's `source_id`; None for a video
    metadata: dict[str, Any] = field(default_factory=dict)  # the export's, without IP addresses


@dataclass
class Post:
    """A post the owner made that is kept (D2)."""

    platform: str
    source_id: str  # its time and its first picture's id: stable from one export to the next
    kind: str  # post, story, archived, checkin, memory
    timestamp: int
    caption: str = ""
    title: str = ""  # the export's own summary ("Maria Costa added 3 new photos.")
    media: list[str] = field(default_factory=list)  # `Media.source_id`, in the post's order
    place: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    tags: list[str] = field(default_factory=list)  # the people tagged, by the name the export gives
    cross_post: Optional[str] = None  # where it was also posted from or to (Instagram, Facebook, Twitter)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Album:
    """An album as the platform names it, or one Caixa makes (Timeline, Stories, …)."""

    platform: str
    source_id: str  # the export's media folder for a platform's album; the kind for Caixa's own
    name: str
    kind: str  # album, timeline, stories, archived, profile, cover, posts
    description: str = ""
    cover: Optional[str] = None  # `Media.source_id`
    modified: Optional[int] = None
    media: list[str] = field(default_factory=list)


@dataclass
class Connection:
    """Someone the owner is connected to on the platform (D16)."""

    platform: str
    name: str
    relation: str  # friend, removed_friend, follower, following
    username: Optional[str] = None
    since: Optional[int] = None


@dataclass
class Export:
    """Everything kept from one export, and what was left out."""

    platform: str
    roots: list[Path]  # the export's top folder (several for an export split into parts)
    owner: Optional[str] = None
    posts: list[Post] = field(default_factory=list)
    media: dict[str, Media] = field(default_factory=dict)
    albums: list[Album] = field(default_factory=list)
    connections: list[Connection] = field(default_factory=list)
    left_out: Counter[str] = field(default_factory=Counter)
    threads: int = 0  # message threads in the export (the Messenger and Instagram importer reads them)
    notes: list[str] = field(default_factory=list)  # what a person should know about this export

    def pictures(self) -> list[str]:
        return [k for k, m in self.media.items() if m.kind == "photo"]

    def videos(self) -> list[str]:
        return [k for k, m in self.media.items() if m.kind == "video"]

    def dates(self) -> dict[str, int]:
        """Each picture's and video's date (D7): the earliest post that shows it, else its own
        `creation_timestamp`. One with neither has no date here."""
        found: dict[str, int] = {}
        for post in self.posts:
            for key in post.media:
                if key not in found or post.timestamp < found[key]:
                    found[key] = post.timestamp
        for key, media in self.media.items():
            if key not in found and media.created is not None:
                found[key] = media.created
        return found


__all__ = ["LEFT_OUT", "PICTURES", "VIDEOS", "Album", "Connection", "Export", "Media", "Post",
           "seconds", "without_ips"]  # fmt: skip
