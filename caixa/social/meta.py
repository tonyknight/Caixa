"""What Meta's two exports (Facebook and Instagram) have in common, for their readers: double-encoded
text, an export found from wherever a person points, its files found by name across the parts of a
split export, and the JSON shapes both use."""

from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Optional

#: The activity folder at the top of each platform's export.
ACTIVITY = {"facebook": "your_facebook_activity", "instagram": "your_instagram_activity"}
#: The other top folders an export may have: a part of a split export may hold only some of them.
TOP_FOLDERS = frozenset({*ACTIVITY.values(), "connections", "personal_information",
                         "logged_information", "ads_information", "preferences",
                         "security_and_login_information", "apps_and_websites_off_of_facebook",
                         "apps_and_websites_off_of_instagram", "media"})  # fmt: skip
#: How deep below the folder a person points at an export's top folder may be.
DEPTH = 3


def mend(text: Any) -> str:
    """Meta's double-encoded text (UTF-8 bytes read as latin-1), mended; proper text is left alone."""
    if not isinstance(text, str):
        return ""
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def _visible(path: Path) -> bool:
    return not path.name.startswith((".", "__MACOSX"))


def _is_root(folder: Path, platform: str) -> bool:
    """`folder` is (a part of) the platform's export: it holds the activity folder, or it is named
    for the platform and holds another of the export's top folders."""
    if (folder / ACTIVITY[platform]).is_dir():
        return True
    return folder.name.lower().startswith(platform) and any((folder / n).is_dir() for n in TOP_FOLDERS)


def roots(source: Path, platform: str) -> list[Path]:
    """The platform's export's top folders in `source` (the export, a folder inside it, a folder
    holding it, or the unpacked parts of a split export); empty when there are none."""
    activity = ACTIVITY[platform]
    for depth, part in enumerate(source.parts):
        if part == activity:  # a folder inside the export: its top is above the activity folder
            return [Path(*source.parts[:depth])]
    found: list[Path] = []
    level = [source]
    for _ in range(DEPTH + 1):
        below: list[Path] = []
        for folder in level:
            if _is_root(folder, platform):
                found.append(folder)
            else:
                below += sorted(p for p in folder.iterdir() if p.is_dir() and _visible(p))
        level = below
    return sorted(found)


class Files:
    """An export's files by name, across its parts, and where each `uri` is."""

    def __init__(self, tops: list[Path]) -> None:
        self.roots = tops
        self.by_name: dict[str, list[Path]] = defaultdict(list)
        for root in tops:
            for folder, dirs, files in os.walk(root):
                dirs[:] = sorted(d for d in dirs if not d.startswith("."))
                for name in files:
                    self.by_name[name].append(Path(folder) / name)

    def named(self, *names: str) -> list[Path]:
        return sorted(p for n in names for p in self.by_name.get(n, []))

    def matching(self, pattern: str) -> list[Path]:
        rule = re.compile(pattern)
        return sorted(p for n, paths in self.by_name.items() if rule.fullmatch(n) for p in paths)

    def locate(self, uri: str) -> Optional[Path]:
        for root in self.roots:
            path = root / uri
            if path.is_file():
                return path
        same = self.by_name.get(Path(uri).name, [])  # (a part unpacked under another top folder)
        return same[0] if len(same) == 1 else None

    def threads(self) -> int:
        """Message threads in the export (read by the Messenger and Instagram importer)."""
        return sum(1 for p in self.named("message_1.json") if "messages" in p.parts)


def load(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def entries(value: Any, *keys: str) -> list[Any]:
    """The list in `value`: the value itself, or under the first of `keys` it has."""
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in keys:
            if isinstance(value.get(key), list):
                return list(value[key])
            if isinstance(value.get(key), dict):
                return [value[key]]
    return []


def exif(item: dict[str, Any]) -> list[dict[str, Any]]:
    """A media item's EXIF entries (photo or video)."""
    metadata = item.get("media_metadata") or {}
    found: list[dict[str, Any]] = []
    for kind in ("photo_metadata", "video_metadata"):
        found += [e for e in (metadata.get(kind) or {}).get("exif_data") or [] if isinstance(e, dict)]
    return found


def position(found: Iterable[dict[str, Any]]) -> tuple[Optional[float], Optional[float]]:
    """The first latitude and longitude among `found`; (None, None) when there is none."""
    for entry in found:
        try:
            latitude, longitude = float(entry["latitude"]), float(entry["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        if latitude or longitude:
            return latitude, longitude
    return None, None


__all__ = ["ACTIVITY", "Files", "entries", "exif", "load", "mend", "position", "roots"]
