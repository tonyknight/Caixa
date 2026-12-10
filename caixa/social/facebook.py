"""The Facebook reader (Social, R2, D2): a Facebook "Download your information" export (JSON format)
into the shape of `caixa.social.model`. It writes nothing.

Where things are in the export (the maintainer's guide):

    your_facebook_activity/posts/your_posts__check_ins__photos_and_videos_1.json   the posts
    your_facebook_activity/posts/album/<n>.json                                    one per album
    your_facebook_activity/posts/your_uncategorized_photos.json                    other_photos_v2
    your_facebook_activity/posts/your_videos.json                                  videos_v2
    your_facebook_activity/posts/posts_on_other_pages_and_profiles.json            (left out)
    your_facebook_activity/posts/media/<Album folder>/<id>.<ext>                   the files
    connections/friends/your_friends.json, removed_friends.json                    friends
    personal_information/profile_information/profile_information.json             the owner

Files are found by name wherever they are in the export, and each `uri` (relative to the export's
top folder) in whichever part of a split export holds it. What is kept and left out is D2: a post is
kept when it shows a picture or a video, unless it is on someone else's profile or page or reshares
someone else's post; one without is a link-share (an `external_context`) or a status. Albums are
known by their media folder (two albums may share a name); a picture no album holds goes in
Timeline; videos go in no album (they are filed under Videos).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional

from caixa.collectors.inputs import InputError
from caixa.social import meta
from caixa.social.meta import entries as _entries
from caixa.social.meta import exif as _exif
from caixa.social.meta import load as _load
from caixa.social.meta import mend
from caixa.social.meta import position as _position
from caixa.social.model import (
    PICTURES,
    VIDEOS,
    Album,
    Connection,
    Export,
    Media,
    Post,
    seconds,
    without_ips,
)

PLATFORM = "facebook"
TIMELINE = "timeline"

#: Posts on someone else's profile, timeline or page (D2).
_OTHER_PROFILE = re.compile(r"\bwrote on\b|\bposted (?:on|to|in)\b.*'s (?:timeline|profile|wall)", re.I)
#: Reshares of someone else's post ("shared a post", "shared Ana Costa's photo"), but not the owner's
#: own memory or a cross-post ("shared a memory", "shared from Instagram", "shared a link").
_RESHARE = re.compile(r"\bshared (?:a post|an? (?:photo|video|album|reel|story)\b|.+'s (?:post|photo|"
                      r"video|album|reel|story|memory|event)\b)", re.I)  # fmt: skip
_MEMORY = re.compile(r"\bshared a memory\b", re.I)
_CHECKIN = re.compile(r"\b(?:was at|checked in|is at)\b", re.I)


def find_roots(source: Path) -> list[Path]:
    """The Facebook export's top folders in `source`: the export itself, a folder inside it, a folder
    holding it, or the unpacked parts of an export split into several zips."""
    source = Path(source)
    if source.is_dir():
        found = meta.roots(source, PLATFORM)
        if found:
            return found
        if meta.roots(source, "instagram"):
            raise InputError(
                f"{source.name} is an Instagram export, not a Facebook one.",
                ["Import it with Instagram instead."],
            )
    raise InputError(
        f"No Facebook export was found in {source}.",
        ["A Facebook export (Accounts Center, Download your information, JSON format) has a "
         f"folder named {meta.ACTIVITY[PLATFORM]} at its top."],
    )  # fmt: skip


class _Reader:
    def __init__(self, roots: list[Path]) -> None:
        self.files = meta.Files(roots)
        self.export = Export(platform=PLATFORM, roots=roots)
        self.missing = 0

    # -- media --

    def media(self, item: Any) -> Optional[str]:
        """Take in a picture or video the export describes; its id, or None when it is not one (or
        its file is missing)."""
        if not isinstance(item, dict) or not isinstance(item.get("uri"), str):
            return None
        uri = item["uri"]
        suffix = Path(uri).suffix.lower()
        kind = "photo" if suffix in PICTURES else "video" if suffix in VIDEOS else None
        if kind is None or uri.startswith(("http:", "https:")):
            return None
        key = Path(uri).stem
        exif = _exif(item)
        latitude, longitude = _position(exif)
        known = self.export.media.get(key)
        if known:  # the same file, described again (a post and its album): fill in what was missing
            known.created = known.created or seconds(item.get("creation_timestamp"))
            known.title = known.title or mend(item.get("title"))
            if known.latitude is None:
                known.latitude, known.longitude = latitude, longitude
            return key
        path = self.files.locate(uri)
        if path is None:
            self.missing += 1
            return None
        self.export.media[key] = Media(
            platform=PLATFORM, source_id=key, uri=uri, path=path, kind=kind,
            created=seconds(item.get("creation_timestamp")), title=mend(item.get("title")),
            latitude=latitude, longitude=longitude,
            metadata=without_ips(item.get("media_metadata") or {}),
        )  # fmt: skip
        return key

    # -- posts --

    def posts(self) -> None:
        for path in self.files.matching(r"your_posts__check_ins__photos_and_videos(?:_\d+)?\.json"):
            for entry in _entries(_load(path), "status_updates_v2"):
                if isinstance(entry, dict):
                    self.post(entry)
        for path in self.files.named("posts_on_other_pages_and_profiles.json"):
            self.export.left_out["other_profile"] += len(_entries(_load(path), "wall_posts_sent_v2"))

    def post(self, entry: dict[str, Any]) -> None:
        title = mend(entry.get("title"))
        caption = next((mend(d["post"]) for d in entry.get("data") or []
                        if isinstance(d, dict) and isinstance(d.get("post"), str)), "")  # fmt: skip
        found = [d for a in entry.get("attachments") or [] if isinstance(a, dict)
                 for d in a.get("data") or [] if isinstance(d, dict)]  # fmt: skip
        shown = [d["media"] for d in found if isinstance(d.get("media"), dict)]
        place = next((d["place"] for d in found if isinstance(d.get("place"), dict)), None)
        linked = any(isinstance(d.get("external_context"), dict) for d in found)
        if _OTHER_PROFILE.search(title):
            self.export.left_out["other_profile"] += 1
            return
        if _RESHARE.search(title):
            self.export.left_out["reshare"] += 1
            return
        keys = [k for k in (self.media(m) for m in shown) if k]
        if not keys:
            self.export.left_out["link" if linked else "status"] += 1
            return
        timestamp = seconds(entry.get("timestamp")) or 0
        latitude = longitude = None
        if place:
            latitude, longitude = _position([place.get("coordinate") or {}])
        cross = None
        if re.search(r"\bfrom instagram\b", title, re.I):
            cross = "Instagram"
        elif re.search(r"\bvia twitter\b", title, re.I):
            cross = "Twitter"
        else:
            sources = [(m.get("cross_post_source") or {}).get("source_app") for m in shown]
            cross = {"IG": "Instagram", "FB": "Facebook"}.get(next((s for s in sources if s), ""), None)
        kind = "memory" if _MEMORY.search(title) else "checkin" if place and _CHECKIN.search(title) else "post"
        tags = [mend(t.get("name") if isinstance(t, dict) else t) for t in entry.get("tags") or []]
        updated = next((d["update_timestamp"] for d in entry.get("data") or []
                        if isinstance(d, dict) and "update_timestamp" in d), None)  # fmt: skip
        self.export.posts.append(Post(
            platform=PLATFORM, source_id=f"{timestamp}-{keys[0]}", kind=kind, timestamp=timestamp,
            caption=caption, title=title, media=keys,
            place=mend(place.get("name")) if place else None, latitude=latitude, longitude=longitude,
            tags=[t for t in tags if t], cross_post=cross,
            metadata=without_ips({"update_timestamp": seconds(updated)} if updated else {}),
        ))  # fmt: skip

    # -- albums, uncategorized photos, videos --

    def albums(self) -> None:
        for path in self.files.matching(r"\d+\.json"):
            if path.parent.name != "album":
                continue
            value = _load(path)
            if not isinstance(value, dict):
                continue
            photos = [p for p in value.get("photos") or [] if isinstance(p, dict)]
            keys = [k for k in (self.media(p) for p in photos) if k]
            keys = [k for k in dict.fromkeys(keys) if self.export.media[k].kind == "photo"]
            if not keys:
                continue
            folder = Path(self.export.media[keys[0]].uri).parent.name
            name = mend(value.get("name")) or folder
            cover = self.media(value.get("cover_photo"))
            for key in keys:
                self.export.media[key].album = folder
            self.export.albums.append(Album(
                platform=PLATFORM, source_id=folder, name=name, kind=_album_kind(name, folder),
                description=mend(value.get("description")),
                cover=cover if cover in keys else keys[0],
                modified=seconds(value.get("last_modified_timestamp")), media=keys,
            ))  # fmt: skip

    def loose(self) -> None:
        for path in self.files.named("your_uncategorized_photos.json"):
            for item in _entries(_load(path), "other_photos_v2"):
                self.media(item)
        for path in self.files.named("your_videos.json"):
            for item in _entries(_load(path), "videos_v2"):
                self.media(item)

    def timeline(self) -> None:
        for media in self.export.media.values():
            if media.kind == "video":
                media.album = None
        alone = [k for k, m in self.export.media.items() if m.kind == "photo" and m.album is None]
        for key in alone:
            self.export.media[key].album = TIMELINE
        if alone:
            self.export.albums.append(Album(platform=PLATFORM, source_id=TIMELINE, name="Timeline",
                                            kind="timeline", media=alone))  # fmt: skip

    # -- people --

    def people(self) -> None:
        for path in self.files.named("your_friends.json", "friends.json"):
            for entry in _entries(_load(path), "friends_v2", "friends"):
                self.connection(entry, "friend")
        for path in self.files.named("removed_friends.json"):
            for entry in _entries(_load(path), "deleted_friends_v2", "deleted_friends"):
                self.connection(entry, "removed_friend")
        for path in self.files.named("profile_information.json"):
            profile = (_load(path) or {}).get("profile_v2") or {}
            self.export.owner = mend((profile.get("name") or {}).get("full_name")) or None

    def connection(self, entry: Any, relation: str) -> None:
        name = mend(entry.get("name")) if isinstance(entry, dict) else ""
        if name and not any(c.name == name and c.relation == relation for c in self.export.connections):
            self.export.connections.append(Connection(
                platform=PLATFORM, name=name, relation=relation,
                since=seconds(entry.get("timestamp"))))  # fmt: skip

    def threads(self) -> None:
        self.export.threads = self.files.threads()


def _album_kind(name: str, folder: str) -> str:
    plain = (name + " " + folder).lower().replace(" ", "")
    if "profilepictures" in plain:
        return "profile"
    if "coverphotos" in plain:
        return "cover"
    return "album"


def read(roots: list[Path]) -> Export:
    """Read a Facebook export (its top folder, or the parts of a split one) into the shape."""
    reader = _Reader([Path(r) for r in roots])
    reader.posts()
    reader.albums()
    reader.loose()
    reader.timeline()
    reader.people()
    reader.threads()
    export = reader.export
    if not export.media:
        details = ["It holds message threads only: import it with Messenger and Instagram."
                   if export.threads else "Its posts folder is missing or empty."]  # fmt: skip
        raise InputError("This Facebook export holds no posts, photos or videos (an export of messages only?).",
                         details)  # fmt: skip
    if reader.missing:
        export.notes.append(f"{reader.missing:,} files the export names are not in it.")
    return export


__all__ = ["PLATFORM", "find_roots", "mend", "read"]
