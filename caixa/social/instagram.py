"""The Instagram reader (Social, R2, D2, D10): an Instagram "Download your information" export (JSON
format) into the shape of `caixa.social.model`. It writes nothing.

Where things are in the export (the maintainer's guide, and where Instagram has moved them since):

    your_instagram_activity/media/posts.json        posts, everything in `label_values`
    your_instagram_activity/media/posts_1.json      posts, a `media` list (also under `content/`)
    your_instagram_activity/media/stories.json      `ig_stories` (or among `other_content.json`'s)
    your_instagram_activity/media/archived_posts.json  `ig_archived_post_media`
    your_instagram_activity/media/profile_photos.json  `ig_profile_picture`
    your_instagram_activity/media/reposts.json      reposts: someone else's posts (left out)
    media/posts/, media/stories/, media/other/      the files (`uri` is relative to the top)
    connections/followers_and_following/followers_1.json, following.json

Instagram has no albums, so Caixa makes four: Posts, Stories, Archived and Profile pictures; a
picture is in the album of what first showed it. Videos are in none (they are filed under Videos).
A cross-post (`cross_post_source`) is kept and marked (D10).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from caixa.collectors.inputs import InputError
from caixa.social import meta
from caixa.social.meta import mend
from caixa.social.model import PICTURES, VIDEOS, Album, Connection, Export, Media, Post, seconds, without_ips

PLATFORM = "instagram"
#: Caixa's albums for Instagram: kind, name, in the order the pages list them.
ALBUMS = (("posts", "Posts"), ("stories", "Stories"), ("archived", "Archived"),
          ("profile", "Profile pictures"))  # fmt: skip
#: The post kind each file's posts are, and the album their pictures go in.
_ALBUM_OF = {"post": "posts", "story": "stories", "archived": "archived"}
_APPS = {"FB": "Facebook", "IG": "Instagram"}


def find_roots(source: Path) -> list[Path]:
    """The Instagram export's top folders in `source` (as `facebook.find_roots` finds Facebook's)."""
    source = Path(source)
    if source.is_dir():
        found = meta.roots(source, PLATFORM)
        if found:
            return found
        if meta.roots(source, "facebook"):
            raise InputError(
                f"{source.name} is a Facebook export, not an Instagram one.",
                ["Import it with Facebook instead."],
            )
    raise InputError(
        f"No Instagram export was found in {source}.",
        ["An Instagram export (Accounts Center, Download your information, JSON format) has a "
         f"folder named {meta.ACTIVITY[PLATFORM]} at its top."],
    )  # fmt: skip


def _labels(entry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(v.get("label")): v for v in entry.get("label_values") or [] if isinstance(v, dict)}


def _float(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number or None


class _Reader:
    def __init__(self, tops: list[Path]) -> None:
        self.files = meta.Files(tops)
        self.export = Export(platform=PLATFORM, roots=tops)
        self.missing = 0

    def media(self, item: Any, album: Optional[str]) -> Optional[str]:
        if not isinstance(item, dict) or not isinstance(item.get("uri"), str) or not item["uri"]:
            return None
        uri = item["uri"]
        suffix = Path(uri).suffix.lower()
        kind = "photo" if suffix in PICTURES else "video" if suffix in VIDEOS else None
        if kind is None or uri.startswith(("http:", "https:")):
            return None
        key = Path(uri).stem
        if key in self.export.media:
            return key
        path = self.files.locate(uri)
        if path is None:
            self.missing += 1
            return None
        latitude, longitude = meta.position(meta.exif(item))
        self.export.media[key] = Media(
            platform=PLATFORM, source_id=key, uri=uri, path=path, kind=kind,
            created=seconds(item.get("creation_timestamp")), title=mend(item.get("title")),
            latitude=latitude, longitude=longitude, album=album if kind == "photo" else None,
            metadata=without_ips(item.get("media_metadata") or {}),
        )  # fmt: skip
        return key

    def post(self, entry: Any, kind: str) -> None:
        """A post, story or archived post, in either schema; one with no picture or video is a
        status and is left out."""
        if not isinstance(entry, dict):
            return
        labels = _labels(entry)
        shown: list[Any] = list(entry.get("media") or [])
        shown += list((labels.get("Media") or {}).get("media") or [])
        if not shown and isinstance(entry.get("uri"), str):  # a story: the entry is the media
            shown = [entry]
        album = _ALBUM_OF[kind]
        keys = list(dict.fromkeys(k for k in (self.media(m, album) for m in shown) if k))
        if not keys:
            if shown or labels or entry.get("title"):
                self.export.left_out["status"] += 1
            return
        first = next((m for m in shown if isinstance(m, dict)), {})
        timestamp = (seconds(entry.get("timestamp")) or seconds(entry.get("creation_timestamp"))
                     or seconds((labels.get("Creation time") or {}).get("timestamp_value"))
                     or seconds(first.get("creation_timestamp")) or 0)  # fmt: skip
        caption = mend((labels.get("Caption") or {}).get("value")) or mend(entry.get("title")) or mend(first.get("title"))
        latitude = _float((labels.get("Latitude") or {}).get("value"))
        longitude = _float((labels.get("Longitude") or {}).get("value"))
        tagged = mend((labels.get("Tagged users") or {}).get("value"))
        apps = [(m.get("cross_post_source") or {}).get("source_app") for m in shown if isinstance(m, dict)]
        app = next((a for a in apps if a), None)
        self.export.posts.append(Post(
            platform=PLATFORM, source_id=f"{timestamp}-{keys[0]}", kind=kind, timestamp=timestamp,
            caption=caption, media=keys, latitude=latitude, longitude=longitude,
            tags=[t.strip() for t in tagged.split(",") if t.strip()],
            cross_post=_APPS.get(app, app) if app else None,
        ))  # fmt: skip

    def read(self) -> None:
        for path in self.files.matching(r"posts(?:_\d+)?\.json"):
            if path.parent.name in ("media", "content"):
                for entry in meta.entries(meta.load(path)):
                    self.post(entry, "post")
        for path in self.files.matching(r"archived_posts(?:_\d+)?\.json"):
            for entry in meta.entries(meta.load(path), "ig_archived_post_media"):
                self.post(entry, "archived")
        for path in self.files.matching(r"stories(?:_\d+)?\.json"):
            if path.parent.name in ("media", "content"):
                for entry in meta.entries(meta.load(path), "ig_stories"):
                    self.post(entry, "story")
        for path in self.files.named("other_content.json"):  # older and newer exports keep stories here
            for entry in meta.entries(meta.load(path), "ig_other_media", "ig_stories"):
                uri = entry.get("uri") if isinstance(entry, dict) else None
                if isinstance(uri, str) and Path(uri).stem not in self.export.media:
                    self.post(entry, "story")
        for path in self.files.named("profile_photos.json"):
            for entry in meta.entries(meta.load(path), "ig_profile_picture"):
                self.media(entry, "profile")
        for path in self.files.matching(r"reposts(?:_\d+)?\.json"):
            self.export.left_out["reshare"] += len(meta.entries(meta.load(path), "ig_reposts"))

    def albums(self) -> None:
        for kind, name in ALBUMS:
            keys = [k for k, m in self.export.media.items() if m.kind == "photo" and m.album == kind]
            if keys:
                self.export.albums.append(Album(platform=PLATFORM, source_id=kind, name=name, kind=kind,
                                                cover=keys[0], media=keys))  # fmt: skip

    def people(self) -> None:
        for relation, pattern, key in (("follower", r"followers(?:_\d+)?\.json", "relationships_followers"),
                                       ("following", r"following(?:_\d+)?\.json", "relationships_following")):  # fmt: skip
            for path in self.files.matching(pattern):
                for entry in meta.entries(meta.load(path), key):
                    if not isinstance(entry, dict):
                        continue
                    data = next((d for d in entry.get("string_list_data") or [] if isinstance(d, dict)), {})
                    username = mend(data.get("value")) or mend(entry.get("title"))
                    if username and not any(c.username == username and c.relation == relation
                                            for c in self.export.connections):  # fmt: skip
                        self.export.connections.append(Connection(
                            platform=PLATFORM, name=username, relation=relation, username=username,
                            since=seconds(data.get("timestamp"))))  # fmt: skip
        for path in self.files.named("personal_information.json"):
            for profile in meta.entries(meta.load(path), "profile_user"):
                data = (profile or {}).get("string_map_data") or {}
                name = mend((data.get("Name") or {}).get("value")) or mend((data.get("Username") or {}).get("value"))
                self.export.owner = self.export.owner or name or None


def read(tops: list[Path]) -> Export:
    """Read an Instagram export (its top folder, or the parts of a split one) into the shape."""
    reader = _Reader([Path(t) for t in tops])
    reader.read()
    reader.albums()
    reader.people()
    export = reader.export
    export.threads = reader.files.threads()
    if not export.media:
        details = ["It holds message threads only: import it with Messenger and Instagram."
                   if export.threads else "Its media folder is missing or empty."]  # fmt: skip
        raise InputError("This Instagram export holds no posts, photos or videos (an export of messages only?).",
                         details)  # fmt: skip
    if reader.missing:
        export.notes.append(f"{reader.missing:,} files the export names are not in it.")
    return export


__all__ = ["ALBUMS", "PLATFORM", "find_roots", "read"]
