"""An export, filed, recorded in the master (Social, R5, D4, D5).

Each post, picture and video is an item (`<platform>:post:<id>`, `<platform>:photo:<id>`,
`<platform>:video:<id>`), so the box's totals, its timeline and its full-text search (a post's caption
is its text) count and find them as they do messages; the social tables hold the rest. Storing the
same export again changes nothing; a newer one adds what is new and updates what changed (a caption
edited since), as messages are. A picture the box already holds under another id (the same file) is
linked, not added. Albums and connections are kept with the import that first brought them.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone, tzinfo
from typing import Any, Optional

from caixa.master import Master
from caixa.social.filing import Filing, local
from caixa.social.model import Export, Post


@dataclass
class Stored:
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    linked: int = 0  # pictures already in the box under another id


def item_id(platform: str, kind: str, source_id: str) -> str:
    return f"{platform}:{kind}:{source_id}"


def known_files(master: Master, platform: str) -> dict[str, str]:
    """The files earlier imports filed: SHA-256 of the export's file → its path in the box."""
    rows = master.connection.execute(
        "SELECT sha256, path FROM social_media WHERE platform = ? AND path IS NOT NULL", (platform,)
    )
    return {str(r[0]): str(r[1]) for r in rows}


def known_folders(master: Master, platform: str) -> dict[str, str]:
    """The folders earlier imports gave albums, by the album's `source_id`."""
    rows = master.connection.execute(
        "SELECT source_id, folder FROM social_albums WHERE platform = ?", (platform,)
    )
    return {str(r[0]): str(r[1]) for r in rows}


def _iso(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()


def _offset(timestamp: int, zone: Optional[tzinfo]) -> int:
    delta = local(timestamp, zone).utcoffset()
    return int(delta.total_seconds() // 60) if delta is not None else 0


def _hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class _Writer:
    def __init__(self, master: Master, export: Export, filed: Filing, import_id: int,
                 zone: Optional[tzinfo]) -> None:  # fmt: skip
        self.zone = zone
        self.db = master.connection
        self.master = master
        self.export = export
        self.filed = filed
        self.import_id = import_id
        self.result = Stored()
        self.media_items: dict[str, str] = {}  # the export's media id → its item in the box
        self.album_ids: dict[str, int] = {}

    def item(self, item_id: str, kind: str, timestamp: int, offset: int, text: Optional[str],
             file_path: Optional[str], content: Any) -> bool:  # fmt: skip
        """Insert or update one item; True when it is new."""
        content_hash = _hash(content)
        row = self.db.execute("SELECT content_hash, version FROM items WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            self.db.execute(
                "INSERT INTO items (id, type, collector, service, timestamp_utc, tz_offset_minutes, "
                "text, file_path, content_hash, version, first_import_id, last_import_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)",
                (item_id, kind, self.export.platform, self.export.platform, _iso(timestamp), offset,
                 text or None, file_path, content_hash, self.import_id, self.import_id),
            )  # fmt: skip
            self.master.log_change(item_id, "insert", 1, self.import_id)
            self.result.inserted += 1
            return True
        if row[0] == content_hash:
            self.result.unchanged += 1
            return False
        version = int(row[1]) + 1
        self.db.execute(
            "UPDATE items SET text = ?, file_path = ?, timestamp_utc = ?, tz_offset_minutes = ?, "
            "content_hash = ?, version = ?, last_import_id = ? WHERE id = ?",
            (text or None, file_path, _iso(timestamp), offset, content_hash, version, self.import_id, item_id),
        )
        self.master.log_change(item_id, "update", version, self.import_id)
        self.result.updated += 1
        return False

    def albums(self) -> None:
        platform = self.export.platform
        for album in self.export.albums:
            folder = self.filed.folders.get(album.source_id)
            if folder is None:
                continue
            self.db.execute(
                "INSERT INTO social_albums (platform, source_id, name, description, folder, kind, "
                "modified_at, first_import_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (platform, source_id) DO UPDATE SET name = excluded.name, "
                "description = excluded.description, kind = excluded.kind, modified_at = excluded.modified_at",
                (platform, album.source_id, album.name, album.description or None, folder, album.kind,
                 _iso(album.modified) if album.modified else None, self.import_id),
            )  # fmt: skip
            (self.album_ids[album.source_id],) = self.db.execute(
                "SELECT id FROM social_albums WHERE platform = ? AND source_id = ?", (platform, album.source_id)
            ).fetchone()

    def media(self) -> None:
        platform = self.export.platform
        for key, media in self.export.media.items():
            filed = self.filed.filed.get(key)
            if filed is None:  # (it could not be read; the import says so)
                continue
            existing = self.db.execute(
                "SELECT item_id, source_id FROM social_media WHERE platform = ? AND (source_id = ? OR sha256 = ?) "
                "ORDER BY source_id = ? DESC",
                (platform, key, filed.sha256, key),
            ).fetchone()
            if existing is not None and existing[1] != key:  # the same file, under another id
                self.media_items[key] = str(existing[0])
                self.result.linked += 1
                continue
            identity = item_id(platform, media.kind, key)
            self.media_items[key] = identity
            self.item(identity, media.kind, filed.taken, filed.offset_minutes, media.title or None, filed.path,
                      {"path": filed.path, "sha256": filed.sha256, "taken": filed.taken,
                       "position": [filed.latitude, filed.longitude]})  # fmt: skip
            self.db.execute(
                "INSERT INTO social_media (item_id, platform, source_id, sha256, kind, path, album_id, taken_at, "
                "latitude, longitude, width, height, thumbnail, metadata) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (item_id) DO UPDATE SET path = excluded.path, album_id = excluded.album_id, "
                "taken_at = excluded.taken_at, latitude = excluded.latitude, longitude = excluded.longitude, "
                "width = COALESCE(excluded.width, width), height = COALESCE(excluded.height, height), "
                "thumbnail = COALESCE(excluded.thumbnail, thumbnail), metadata = excluded.metadata",
                (identity, platform, key, filed.sha256, media.kind, filed.path,
                 self.album_ids.get(media.album or ""), _iso(filed.taken), filed.latitude, filed.longitude,
                 filed.width, filed.height, filed.thumbnail, json.dumps(media.metadata, ensure_ascii=False)),
            )  # fmt: skip
        for album in self.export.albums:  # (Caixa's own albums, such as Timeline, show their first picture)
            cover = self.media_items.get(album.cover or (album.media[0] if album.media else ""))
            if cover and album.source_id in self.album_ids:
                self.db.execute("UPDATE social_albums SET cover_item_id = ? WHERE id = ?",
                                (cover, self.album_ids[album.source_id]))  # fmt: skip

    def post(self, post: Post) -> None:
        platform = self.export.platform
        identity = item_id(platform, "post", post.source_id)
        shown = [self.media_items[k] for k in post.media if k in self.media_items]
        metadata = {**post.metadata, "tags": post.tags}
        self.item(identity, "post", post.timestamp, _offset(post.timestamp, self.zone), post.caption, None,
                  {"caption": post.caption, "media": shown, "place": post.place, "tags": post.tags,
                   "kind": post.kind, "cross_post": post.cross_post})  # fmt: skip
        if post.kind not in ("story", "archived"):  # (where the post is shown: search inside the texts links there)
            from caixa.social.filing import platform_folder

            self.db.execute("UPDATE items SET file_path = ?, anchor = ? WHERE id = ?",
                            (f"{platform_folder(platform)}/Posts/Posts.html", f"#post-{post.source_id}", identity))  # fmt: skip
        self.db.execute(
            "INSERT INTO social_posts (item_id, platform, source_id, kind, title, place, latitude, longitude, "
            "cross_post, metadata) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (item_id) DO UPDATE SET "
            "kind = excluded.kind, title = excluded.title, place = excluded.place, latitude = excluded.latitude, "
            "longitude = excluded.longitude, cross_post = excluded.cross_post, metadata = excluded.metadata",
            (identity, platform, post.source_id, post.kind, post.title or None, post.place, post.latitude,
             post.longitude, post.cross_post, json.dumps(metadata, ensure_ascii=False)),
        )  # fmt: skip
        self.db.execute("DELETE FROM social_post_media WHERE post_item_id = ?", (identity,))
        self.db.executemany(
            "INSERT OR IGNORE INTO social_post_media (post_item_id, media_item_id, position) VALUES (?, ?, ?)",
            [(identity, media, number) for number, media in enumerate(shown)],
        )

    def connections(self) -> None:
        for connection in self.export.connections:
            self.db.execute(
                "INSERT INTO social_connections (platform, name, username, relation, since, first_import_id) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (platform, relation, name) DO UPDATE SET "
                "username = COALESCE(excluded.username, username), since = COALESCE(excluded.since, since)",
                (connection.platform, connection.name, connection.username, connection.relation,
                 _iso(connection.since) if connection.since else None, self.import_id),
            )  # fmt: skip


def store(master: Master, export: Export, filed: Filing, import_id: int,
          zone: Optional[tzinfo] = None) -> Stored:  # fmt: skip
    """Record `export` (filed as `filed`) in the master as import `import_id`; the caller commits.
    `zone` is the time zone of the posts' local times (the computer's by default, as in filing)."""
    writer = _Writer(master, export, filed, import_id, zone)
    writer.albums()
    writer.media()
    for post in export.posts:
        writer.post(post)
    writer.connections()
    return writer.result


__all__ = ["Stored", "item_id", "known_files", "known_folders", "store"]
