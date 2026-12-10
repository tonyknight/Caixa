"""Filing a social export's pictures and videos in the box (Social, R3, D6–D8).

    Social/<Platform>/Photos/<Album>/(YYYY-MM-DD) HH-MM-SS.<ext>
    Social/<Platform>/Videos/(YYYY-MM-DD) HH-MM-SS.<ext>

An album's folder is named as the platform shows the album, made safe for every file system; two
albums of one name are told apart by their year. A picture's date is its post's (D7), in the
computer's local time zone (the owner's), and names the file.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, tzinfo
from typing import Mapping, Optional

from chattr.attachment_manager import safe_name

from caixa.social.model import Album, Export

#: The platforms' folders in the box, by platform.
PLATFORM_NAMES = {"facebook": "Facebook", "instagram": "Instagram"}
PHOTOS = "Photos"
VIDEOS = "Videos"


def platform_folder(platform: str) -> str:
    """`Social/Facebook`: where a platform's files and pages are, relative to the box."""
    return f"Social/{PLATFORM_NAMES.get(platform, safe_name(platform.title(), 'Other'))}"


def _year(album: Album, export: Export) -> Optional[int]:
    if album.modified:
        return datetime.fromtimestamp(album.modified).year
    dates = export.dates()
    found = [dates[k] for k in album.media if k in dates]
    return datetime.fromtimestamp(min(found)).year if found else None


def album_folders(export: Export, known: Optional[Mapping[str, str]] = None) -> dict[str, str]:
    """Each album's folder (relative to the box), by the album's `source_id`. `known` holds the
    folders already given (by an earlier import); they are kept."""
    known = dict(known or {})
    base = f"{platform_folder(export.platform)}/{PHOTOS}"
    folders: dict[str, str] = {a.source_id: known[a.source_id] for a in export.albums if a.source_id in known}
    taken = {f.casefold() for f in folders.values()} | {f.casefold() for f in known.values()}
    fresh = [a for a in export.albums if a.source_id not in folders]
    by_name: dict[str, list[Album]] = defaultdict(list)
    for album in fresh:
        by_name[safe_name(album.name, "Album").casefold()].append(album)
    for album in fresh:
        name = safe_name(album.name, "Album")
        if len(by_name[name.casefold()]) > 1 or f"{base}/{name}".casefold() in taken:
            year = _year(album, export)
            name = f"{name} ({year})" if year else name
        candidate, number = f"{base}/{name}", 2
        while candidate.casefold() in taken:
            candidate, number = f"{base}/{name} {number}", number + 1
        folders[album.source_id] = candidate
        taken.add(candidate.casefold())
    return folders


def local(timestamp: int, zone: Optional[tzinfo] = None) -> datetime:
    """The moment in the computer's time zone (or `zone`), aware of its offset."""
    return datetime.fromtimestamp(timestamp, zone) if zone else datetime.fromtimestamp(timestamp).astimezone()


def stem(moment: datetime) -> str:
    """A file's name without its suffix: `(2016-07-04) 21-30-00`."""
    return f"({moment:%Y-%m-%d}) {moment:%H-%M-%S}"


def offset(moment: datetime) -> str:
    """The moment's UTC offset as EXIF writes it: `-05:00`."""
    delta = moment.utcoffset()
    minutes = int(delta.total_seconds() // 60) if delta is not None else 0
    sign = "-" if minutes < 0 else "+"
    return f"{sign}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"


__all__ = ["PHOTOS", "PLATFORM_NAMES", "VIDEOS", "album_folders", "local", "offset", "platform_folder", "stem"]
