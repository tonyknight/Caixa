"""The Social pages (Social, R8–R11, D12–D15): what the box shows of each platform imported, beside
the box's other pages and with the same left bar.

    Social/<Platform>/<Platform>.html      the platform's dashboard

The pages are drawn after an import and again whenever the index is (they carry its left bar). Each
is written only when it changed; a page drawn before and not wanted now (its platform is gone) is
removed. A box with no conversations has no index of Chattr's, so it gets the small index, which
leads to its documents and its social pages.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any, Optional
from urllib.parse import quote

from caixa.box import Box
from caixa.documents.sidebar import sidebar
from caixa.social.filing import PLATFORM_NAMES, platform_folder
from caixa.social.sidebar import PEOPLE

TEMPLATES = Path(__file__).resolve().parent / "templates"
#: Where the pages drawn last time are listed, relative to `.caixa/`.
RECORD = "social-pages.json"
#: How many tagged people a dashboard lists.
TAGGED = 12
#: The posts a Posts page carries itself; the rest are data pieces beside it (`Posts/.data/`).
FIRST_SCREEN = 30
#: The pictures a Photos page carries itself; the rest are data pieces beside it (`Photos/.data/`).
FIRST_PICTURES = 150
#: The friends or followers a page carries itself; the rest are data pieces beside it.
FIRST_PEOPLE = 200
DATA = ".data"
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")  # fmt: skip
HEAT_LEVELS = 7


@dataclass
class Drawn:
    pages: int = 0
    written: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)


def environment() -> Any:
    """Jinja, finding Social's templates, then the documents' and Chattr's (its `base.html`,
    `find.js`, `lightbox.js`)."""
    import chattr
    from jinja2 import ChoiceLoader, Environment, FileSystemLoader, select_autoescape

    from caixa.documents.pages import TEMPLATES as DOCUMENTS

    chattrs = Path(chattr.__file__).resolve().parent / "templates"
    return Environment(
        loader=ChoiceLoader([FileSystemLoader(str(p)) for p in (TEMPLATES, DOCUMENTS, chattrs)]),
        autoescape=select_autoescape(["html"]),
        keep_trailing_newline=False,
    )


def _href(path: str, folder: PurePosixPath) -> str:
    """`path` (relative to the box) as a link from a page in `folder`."""
    return quote(os.path.relpath(path, str(folder)).replace(os.sep, "/"), safe="/()#")


def _plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def _span(first: Optional[int], last: Optional[int]) -> str:
    if not first:
        return ""
    return str(first) if first == last else f"{first}–{last}"


class _Reader:
    """What the pages show of one platform, read from the master once."""

    def __init__(self, box: Box, platform: str) -> None:
        self.box = box
        self.platform = platform
        with box.master(read_only=True) as master:
            db = master.connection
            self.posts = db.execute(
                "SELECT i.id, i.timestamp_utc, i.tz_offset_minutes, i.text, p.kind, p.place, p.cross_post, "
                "p.metadata FROM social_posts p JOIN items i ON i.id = p.item_id WHERE p.platform = ? "
                "ORDER BY i.timestamp_utc DESC",
                (platform,),
            ).fetchall()
            self.media = db.execute(
                "SELECT m.item_id, m.kind, m.path, m.thumbnail, m.album_id, m.taken_at, m.width, m.height, "
                "i.tz_offset_minutes, i.text FROM social_media m JOIN items i ON i.id = m.item_id "
                "WHERE m.platform = ? AND m.path IS NOT NULL ORDER BY m.taken_at DESC, m.path DESC",
                (platform,),
            ).fetchall()
            self.albums = db.execute(
                "SELECT a.id, a.name, a.folder, a.kind, a.cover_item_id, COUNT(m.item_id) FROM social_albums a "
                "JOIN social_media m ON m.album_id = a.id AND m.kind = 'photo' WHERE a.platform = ? "
                "GROUP BY a.id",
                (platform,),
            ).fetchall()
            self.tags = db.execute(
                "SELECT COALESCE(pe.name, f.name), f.status = 'matched', COUNT(DISTINCT fi.item_id) "
                "FROM found_name_items fi JOIN found_names f ON f.id = fi.found_name_id "
                "JOIN social_posts sp ON sp.item_id = fi.item_id LEFT JOIN people pe ON pe.id = f.person_id "
                "WHERE f.source = 'photo_tag' AND sp.platform = ? GROUP BY COALESCE(pe.name, f.name) "
                "ORDER BY 3 DESC, 1 COLLATE NOCASE",
                (platform,),
            ).fetchall()
            self.shown = db.execute(
                "SELECT pm.post_item_id, m.item_id, m.kind, m.path, m.thumbnail, m.album_id FROM social_post_media pm "
                "JOIN social_media m ON m.item_id = pm.media_item_id JOIN social_posts p ON p.item_id = pm.post_item_id "
                "WHERE p.platform = ? AND m.path IS NOT NULL ORDER BY pm.post_item_id, pm.position",
                (platform,),
            ).fetchall()
            self.tag_people = {
                str(r[0]): (str(r[1]) if r[1] is not None else None)
                for r in db.execute(
                    "SELECT f.normalized, pe.name FROM found_names f LEFT JOIN people pe ON pe.id = f.person_id "
                    "AND f.status = 'matched' WHERE f.source = 'photo_tag'"
                )
            }
            self.connections = db.execute(
                "SELECT c.name, c.username, c.relation, f.status, f.id, pe.name, pe.category, c.since, "
                "pe.subcategory_id FROM social_connections c LEFT JOIN found_names f ON f.id = c.found_name_id "
                "LEFT JOIN people pe ON pe.id = f.person_id AND f.status = 'matched' WHERE c.platform = ? "
                "ORDER BY c.name COLLATE NOCASE",
                (platform,),
            ).fetchall()
            self.subcategories = {int(r[0]): (str(r[1]), r[2]) for r in db.execute(
                "SELECT id, name, parent_id FROM subcategories")}  # fmt: skip

    def year(self, stamp: str, offset: Optional[int]) -> int:
        return (datetime.fromisoformat(stamp) + timedelta(minutes=offset or 0)).year

    def own_posts(self) -> list[Any]:
        return [p for p in self.posts if p[4] not in ("story", "archived")]

    def album_order(self) -> list[Any]:
        kinds = {"posts": 0, "stories": 1, "archived": 2, "profile": 3}
        return sorted(self.albums, key=lambda a: (kinds.get(str(a[3]), 9) if self.platform == "instagram" else 0,
                                                  str(a[2]).casefold()))  # fmt: skip

    def people(self) -> dict[str, Any]:
        """Friends or followers: one each (a follower who is followed too is one person)."""
        found: dict[str, str] = {}
        for row in self.connections:
            name, username, status = row[0], row[1], row[3]
            key = str(username or name)
            if found.get(key) != "matched":
                found[key] = str(status or "pending")
        matched = sum(1 for s in found.values() if s == "matched")
        return {"total": len(found), "matched": matched, "waiting": len(found) - matched}


def _dashboard(box: Box, platform: str, reader: _Reader, environment: Any) -> str:
    name = PLATFORM_NAMES.get(platform, platform.title())
    base = platform_folder(platform)
    folder = PurePosixPath(base)
    own = reader.own_posts()
    stories = sum(1 for p in reader.posts if p[4] == "story")
    archived = sum(1 for p in reader.posts if p[4] == "archived")
    pictures = [m for m in reader.media if m[1] == "photo"]
    videos = [m for m in reader.media if m[1] == "video"]
    by_year = Counter(reader.year(str(p[1]), p[2]) for p in own)
    years_all = sorted({*by_year, *(reader.year(str(m[5]), 0) for m in reader.media if m[5])})
    first, last = (years_all[0], years_all[-1]) if years_all else (None, None)
    label, page = PEOPLE.get(platform, ("People", "People.html"))
    people = reader.people()
    totals = [{"label": "posts", "value": f"{len(own):,}"}, {"label": "pictures", "value": f"{len(pictures):,}"},
              {"label": "videos", "value": f"{len(videos):,}"}, {"label": "albums", "value": f"{len(reader.albums):,}"}]  # fmt: skip
    if stories:
        totals.append({"label": "stories", "value": f"{stories:,}"})
    if archived:
        totals.append({"label": "archived", "value": f"{archived:,}"})
    if people["total"]:
        totals.append({"label": label.lower(), "value": f"{people['total']:,}"})
    if first and last:
        totals.append({"label": "years", "value": f"{last - first + 1:,}", "note": _span(first, last)})
    top = max(by_year.values()) if by_year else 0
    years = [{"year": y, "count": f"{by_year.get(y, 0):,}", "height": round(100 * by_year.get(y, 0) / top, 1) if top else 0}
             for y in range(first, last + 1)] if first and last and by_year else []  # fmt: skip
    thumbnails = {str(m[0]): str(m[3]) for m in reader.media if m[3]}
    albums = []
    for album_id, album_name, album_folder, _kind, cover, count in reader.album_order():
        thumb = thumbnails.get(str(cover or ""))
        albums.append({"name": PurePosixPath(str(album_folder)).name, "count": f"{count:,}",
                       "href": _href(f"{base}/Photos/Photos.html#album-{album_id}", folder),
                       "cover": _href(thumb, folder) if thumb else ""})  # fmt: skip
    go = [{"label": "Posts", "href": _href(f"{base}/Posts/Posts.html", folder), "count": f"{len(own):,}"}] if own else []
    if pictures:
        go.append({"label": "Photos", "href": _href(f"{base}/Photos/Photos.html", folder), "count": f"{len(pictures):,}"})
    if videos:
        go.append({"label": "Videos", "href": _href(f"{base}/Videos/Videos.html", folder), "count": f"{len(videos):,}"})
    if people["total"]:
        go.append({"label": label, "href": _href(f"{base}/{page}", folder), "count": f"{people['total']:,}"})
    summary = ", ".join(x for x in (_plural(len(own), "post", "posts"), _span(first, last)) if x) + "."
    current = f"{base}/{name}.html"
    return str(environment.get_template("platform.html").render(
        page_title=name, heading=name, crumb=name, platform=platform, name=name, summary=summary,
        sidebar=sidebar(box, folder, current), home=_href("index.html", folder),
        totals=totals, go=go, years=years, albums=albums,
        tagged=[{"name": str(t[0]), "matched": bool(t[1]), "count": f"{t[2]:,}"} for t in reader.tags[:TAGGED]],
        people={"label": label, "href": _href(f"{base}/{page}", folder), **people} if people["total"] else None,
    ))  # fmt: skip


def _local(stamp: str, offset: Optional[int]) -> datetime:
    from datetime import timezone

    zone = timezone(timedelta(minutes=offset or 0))
    return datetime.fromisoformat(stamp).astimezone(zone)


def _posts_page(box: Box, platform: str, reader: _Reader, environment: Any) -> tuple[str, list[str]]:
    """The Posts page and the cards past its first screen (for the data pieces)."""
    from chattr import datapieces
    from chattr.pages import heat_levels

    from caixa.documents.pages import _identity_pages
    from caixa.identities import fold

    name = PLATFORM_NAMES.get(platform, platform.title())
    base = platform_folder(platform)
    folder = PurePosixPath(f"{base}/Posts")
    own = reader.own_posts()
    shown: dict[str, list[Any]] = {}
    for row in reader.shown:
        shown.setdefault(str(row[0]), []).append(row)
    albums = {int(a[0]): PurePosixPath(str(a[2])).name for a in reader.albums}
    people = sorted({p for p in reader.tag_people.values() if p})
    pages = {who: page for who, page in _identity_pages(box, people).items() if (box.root / page).is_file()}
    card = environment.get_template("post.html").module.post
    months: Counter[tuple[int, int]] = Counter()
    by_year: Counter[int] = Counter()
    html: list[str] = []
    for item, stamp, offset, text, kind, place, cross, metadata in own:
        moment = _local(str(stamp), offset)
        months[(moment.year, moment.month)] += 1
        by_year[moment.year] += 1
        media = []
        album = None
        for _post, _media, media_kind, path, thumb, album_id in shown.get(str(item), []):
            media.append({"video": media_kind == "video", "href": _href(str(path), folder),
                          "thumb": _href(str(thumb), folder) if thumb else ""})  # fmt: skip
            if album is None and album_id is not None and int(album_id) in albums:
                album = {"name": albums[int(album_id)], "href": _href(f"{base}/Photos/Photos.html#album-{album_id}", folder)}
        tags = []
        for tag in (json.loads(metadata or "{}").get("tags") or []):
            who = reader.tag_people.get(fold(str(tag)))
            page = pages.get(who) if who else None
            tags.append({"name": who or str(tag), "href": _href(page, folder) if page else ""})
        html.append(str(card({
            "anchor": "post-" + str(item).split(":", 2)[-1], "year": moment.year, "iso": moment.isoformat(),
            "when": f"{moment.day} {MONTHS[moment.month - 1]} {moment.year}, {moment:%H:%M}",
            "place": place or "", "kind": "Memory" if kind == "memory" else "",
            "cross": cross or "", "caption": text or "", "alt": (text or "")[:120], "media": media,
            "album": album, "tags": tags,
        })).strip())  # fmt: skip
    years_held = sorted(by_year)
    heat_years = list(range(years_held[0], years_held[-1] + 1)) if years_held else []
    shade = heat_levels(dict(months), HEAT_LEVELS)
    heat = [{"name": MONTHS[m - 1], "cells": [
        {"year": y, "level": shade.get((y, m), 0),
         "title": f"{MONTHS[m - 1]} {y}: {_plural(months[(y, m)], 'post', 'posts')}" if months.get((y, m))
         else f"{MONTHS[m - 1]} {y}: none"} for y in heat_years]} for m in range(1, 13)]  # fmt: skip
    rest = html[FIRST_SCREEN:]
    first, last = (years_held[0], years_held[-1]) if years_held else (None, None)
    page = environment.get_template("posts.html").render(
        page_title=f"{name} posts", heading="Posts", crumb=f"{name} › Posts", platform=platform,
        summary=", ".join(x for x in (_plural(len(own), "post", "posts"), _span(first, last)) if x) + ".",
        sidebar=sidebar(box, folder, f"{base}/Posts/Posts.html"), home=_href("index.html", folder),
        heat=heat, heat_years=heat_years, total=len(html),
        years=[{"year": y, "count": f"{by_year[y]:,}"} for y in sorted(by_year, reverse=True)],
        rows=html[:FIRST_SCREEN],
        pieces=[f"{DATA}/{n}" for n, _ in datapieces.pieces("posts", rest)] if rest else [],
    )  # fmt: skip
    return str(page), rest


def _photos_page(box: Box, platform: str, reader: _Reader, environment: Any) -> tuple[str, list[str]]:
    """The Photos page and the thumbnails past its first screen (for the data pieces)."""
    from chattr import datapieces
    from markupsafe import Markup

    name = PLATFORM_NAMES.get(platform, platform.title())
    base = platform_folder(platform)
    folder = PurePosixPath(f"{base}/Photos")
    tiles: list[str] = []
    for item, kind, path, thumb, album_id, taken, _w, _h, offset, _text in reader.media:
        if kind != "photo":
            continue
        moment = _local(str(taken), offset) if taken else None
        day = f"{moment:%Y-%m-%d}" if moment else ""
        when = f"{moment.day} {MONTHS[moment.month - 1]} {moment.year}" if moment else ""
        tiles.append(str(Markup(
            '<span class="attachment" data-album="{album}" data-day="{day}"><a href="{href}"><img src="{src}" '
            'alt="{alt}" title="{alt}" loading="lazy"></a></span>'
        ).format(album=album_id if album_id is not None else "", day=day, href=_href(str(path), folder),
                 src=_href(str(thumb), folder) if thumb else _href(str(path), folder),
                 alt=f"Posted {when}" if when else "A picture")))  # fmt: skip
    albums = [{"key": a[0], "name": PurePosixPath(str(a[2])).name, "count": f"{a[5]:,}"} for a in reader.album_order()]
    rest = tiles[FIRST_PICTURES:]
    page = environment.get_template("photos.html").render(
        page_title=f"{name} photos", heading="Photos", crumb=f"{name} › Photos", platform=platform,
        summary=f"{_plural(len(tiles), 'picture', 'pictures')} in {_plural(len(albums), 'album', 'albums')}.",
        sidebar=sidebar(box, folder, f"{base}/Photos/Photos.html"), home=_href("index.html", folder),
        albums=albums, total=len(tiles), rows=tiles[:FIRST_PICTURES],
        pieces=[f"{DATA}/{n}" for n, _ in datapieces.pieces("photos", rest)] if rest else [],
    )  # fmt: skip
    return str(page), rest


def _videos_page(box: Box, platform: str, reader: _Reader, environment: Any) -> str:
    name = PLATFORM_NAMES.get(platform, platform.title())
    base = platform_folder(platform)
    folder = PurePosixPath(f"{base}/Videos")
    captions: dict[str, str] = {}  # a video's caption is that of the first post showing it (not the export's label)
    for post in reversed(reader.own_posts()):
        for row in reader.shown:
            if str(row[0]) == str(post[0]) and post[3]:
                captions.setdefault(str(row[1]), str(post[3]))
    videos = []
    for item, kind, path, thumb, _album, taken, _w, _h, offset, _label in reader.media:
        if kind != "video":
            continue
        text = captions.get(str(item), "")
        moment = _local(str(taken), offset) if taken else None
        videos.append({"href": _href(str(path), folder), "poster": _href(str(thumb), folder) if thumb else "",
                       "iso": moment.isoformat() if moment else "", "caption": text or "",
                       "when": f"{moment.day} {MONTHS[moment.month - 1]} {moment.year}, {moment:%H:%M}" if moment else ""})  # fmt: skip
    return str(environment.get_template("videos.html").render(
        page_title=f"{name} videos", heading="Videos", crumb=f"{name} › Videos", platform=platform,
        summary=f"{_plural(len(videos), 'video', 'videos')}.",
        sidebar=sidebar(box, folder, f"{base}/Videos/Videos.html"), home=_href("index.html", folder),
        videos=videos,
    ))  # fmt: skip


_RELATIONS = {"friend": "Friend", "removed_friend": "Removed friend", "follower": "Follower", "following": "Following"}


def _people_page(box: Box, platform: str, reader: _Reader, environment: Any) -> tuple[str, list[str]]:
    """The Friends (Facebook) or Followers (Instagram) page and the tiles past its first screen."""
    from chattr import datapieces
    from chattr.pages import _hue, _initials

    from caixa.documents.pages import _identity_pages
    from caixa.master import SORTED
    from caixa.photos.people import faces

    name = PLATFORM_NAMES.get(platform, platform.title())
    base = platform_folder(platform)
    seen = faces(box)
    folder = PurePosixPath(base)
    label, page_name = PEOPLE.get(platform, ("People", "People.html"))
    key = label.lower()
    people: dict[str, dict[str, Any]] = {}
    for who, username, relation, status, found, identity, category, since, sub in reader.connections:
        one = people.setdefault(str(username or who), {
            "name": str(who), "found": found or "", "status": str(status or "pending"), "relations": [],
            "identity": str(identity) if identity else "", "category": str(category or ""), "since": since,
            "sub": sub,
        })  # fmt: skip
        one["relations"].append(str(relation))
        if identity and not one["identity"]:
            one.update(identity=str(identity), category=str(category or ""), status="matched", sub=sub)
    pages = {who: page for who, page in _identity_pages(box, sorted({p["identity"] for p in people.values() if p["identity"]})).items()
             if (box.root / page).is_file()}  # fmt: skip
    card = environment.get_template("person.html").module.person
    html: list[str] = []
    for one in people.values():
        relations = sorted(set(one["relations"]), key=list(_RELATIONS).index)
        meta = " · ".join(_RELATIONS[r] for r in relations)
        if relations == ["friend"] and one["since"]:
            meta = f"Friend since {str(one['since'])[:4]}"
        chain: list[str] = []
        here = one["sub"]
        while here is not None and int(here) in reader.subcategories and len(chain) < 4:
            chain.insert(0, reader.subcategories[int(here)][0])
            here = reader.subcategories[int(here)][1]
        catpath = "/".join([SORTED.get(one["category"], one["category"].capitalize()) if one["category"] else "Unassigned", *chain])
        shown = one["identity"] or one["name"]
        html.append(str(card({
            "found": one["found"], "status": one["status"], "relations": " ".join(relations), "name": one["name"],
            "hue": _hue(shown), "initials": _initials(shown), "meta": meta, "identity": one["identity"],
            "face": _href(seen[one["identity"]], folder).replace("#", "%23") if one["identity"] in seen else "",
            "href": _href(pages[one["identity"]], folder) if one["identity"] in pages else "", "catpath": catpath,
        })).strip())  # fmt: skip
    matched = sum(1 for p in people.values() if p["status"] == "matched")
    rest = html[FIRST_PEOPLE:]
    page = environment.get_template("people.html").render(
        page_title=f"{name} {key}", heading=label, crumb=f"{name} › {label}", platform=platform, label=label, key=key,
        one="friend" if platform == "facebook" else "follower",
        summary=f"{len(people):,} {key}: {matched:,} matched to identities, {len(people) - matched:,} waiting.",
        sidebar=sidebar(box, folder, f"{base}/{page_name}"), home=_href("index.html", folder),
        total=len(people), matched=matched, waiting=len(people) - matched,
        followers=sum(1 for p in people.values() if "follower" in p["relations"]) if platform == "instagram" else None,
        following=sum(1 for p in people.values() if "following" in p["relations"]) if platform == "instagram" else None,
        rows=html[:FIRST_PEOPLE],
        pieces=[f"{DATA}/{n}" for n, _ in datapieces.pieces(key, rest)] if rest else [],
    )  # fmt: skip
    return str(page), rest


def _record(box: Box) -> list[str]:
    try:
        return [str(p) for p in json.loads((box.caixa_dir / RECORD).read_text(encoding="utf-8"))]
    except (OSError, ValueError):
        return []


def _write(box: Box, path: str, html: str, drawn: Drawn) -> None:
    drawn.pages += 1
    target = box.root / path
    if target.is_file() and target.read_text(encoding="utf-8") == html:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    drawn.written.append(path)


def platforms(box: Box) -> list[str]:
    """The platforms the box holds something of."""
    if not box.master_path.exists():
        return []
    try:
        with box.master(read_only=True) as master:
            held = {str(r[0]) for r in master.connection.execute("SELECT DISTINCT platform FROM social_media")}
            held |= {str(r[0]) for r in master.connection.execute("SELECT DISTINCT platform FROM social_posts")}
    except Exception:  # an older database, before the social tables
        return []
    return [p for p in PLATFORM_NAMES if p in held]


def draw_social(box: Box) -> Drawn:
    """Draw every Social page of the box (see the module text)."""
    from caixa.documents.pages import small_index

    drawn = Drawn()
    wanted: list[str] = []
    jinja = environment()
    for platform in platforms(box):
        reader = _Reader(box, platform)
        name = PLATFORM_NAMES.get(platform, platform.title())
        path = f"{platform_folder(platform)}/{name}.html"
        _write(box, path, _dashboard(box, platform, reader, jinja), drawn)
        wanted.append(path)
        if reader.own_posts():
            from chattr import datapieces

            posts = f"{platform_folder(platform)}/Posts/Posts.html"
            html, rest = _posts_page(box, platform, reader, jinja)
            _write(box, posts, html, drawn)
            datapieces.write(box.root / platform_folder(platform) / "Posts" / DATA, "posts", rest)
            wanted.append(posts)
        if any(m[1] == "photo" for m in reader.media):
            from chattr import datapieces

            photos = f"{platform_folder(platform)}/Photos/Photos.html"
            html, rest = _photos_page(box, platform, reader, jinja)
            _write(box, photos, html, drawn)
            datapieces.write(box.root / platform_folder(platform) / "Photos" / DATA, "photos", rest)
            wanted.append(photos)
        if any(m[1] == "video" for m in reader.media):
            videos = f"{platform_folder(platform)}/Videos/Videos.html"
            _write(box, videos, _videos_page(box, platform, reader, jinja), drawn)
            wanted.append(videos)
        if reader.connections:
            from chattr import datapieces

            label, page_name = PEOPLE.get(platform, ("People", "People.html"))
            people = f"{platform_folder(platform)}/{page_name}"
            html, rest = _people_page(box, platform, reader, jinja)
            _write(box, people, html, drawn)
            datapieces.write(box.root / platform_folder(platform) / DATA, label.lower(), rest)
            wanted.append(people)
    for old in _record(box):
        if old not in wanted and (box.root / old).is_file():
            (box.root / old).unlink()
            drawn.removed.append(old)
    (box.caixa_dir / RECORD).write_text(json.dumps(sorted(wanted), indent=1) + "\n", encoding="utf-8")
    small_index(box)
    return drawn


__all__ = ["Drawn", "draw_social", "environment", "platforms"]
