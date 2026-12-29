"""The settings of a library, `.qfoto/library.yaml` (Schema, section 9).

A person can read the file without qfoto: every key is written, the defaults too, each with what it
means. Keys qfoto does not know are kept.
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass, field, fields
from pathlib import Path, PurePosixPath
from typing import Any
from zoneinfo import ZoneInfo

import yaml

from qfoto.errors import QfotoError
from qfoto.files import write_text
from qfoto.months import MONTHS

VERSION = 3

PHOTO_TYPES = ["jpg", "jpeg", "png", "webp", "gif"]
CONVERT_TYPES = [
    "heic", "heif", "hif", "tif", "tiff", "dng", "cr2", "cr3", "nef", "arw", "raf", "orf", "rw2", "pef", "srw",
]  # fmt: skip
VIDEO_TYPES = ["mov", "mp4", "m4v", "avi"]

CHOICES = {
    "naming": ("date", "original"),
    "tree_style": ("extended", "simple"),
    "handling": ("copy", "move"),
    "duplicates": ("skip", "keep"),
    "time_zone_policy": ("local_wall_clock",),
}

EXPLAINED = {
    "config_version": "the form of this file",
    "library_id": "the same as cx_library.library_id in the database",
    "app": "the program that keeps this library",
    "photo_folder": "where photos are filed, inside this Master Folder; . is the folder itself",
    "video_folder": "the same for videos",
    "naming": "date: (2023-07-04) 18-30-05 [042].JPG; original: the photo's own name",
    "tree_style": "extended: 2023/7 - July; simple: 2023/July",
    "month_language": "the language of the month folders",
    "photo_types": "taken in as they are",
    "convert_types": "taken in as a JPEG; the original stays where it was",
    "video_types": "videos taken in as they are",
    "videos": "false: videos are left where they are, but for the clips of Live Photos",
    "handling": "copy: leave the photos where they came from too; move: do not",
    "duplicates": "skip or keep a photo that is already here",
    "time_zone_policy": "dates are the time the camera showed",
    "time_zone": "for videos that only say the time in UTC",
    "file_undated": "true: a scan files a photo in Undated that has gained a date",
    "street_maps": "true: download street maps of where photos were taken, from Protomaps' server",
    "overrides": "other rules for videos, if any",
}


@dataclass
class Config:
    library_id: str
    time_zone: str
    config_version: int = VERSION
    app: str = "qfoto"
    photo_folder: str = "."
    video_folder: str = "."
    naming: str = "date"
    tree_style: str = "extended"
    month_language: str = "en"
    photo_types: list[str] = field(default_factory=lambda: list(PHOTO_TYPES))
    convert_types: list[str] = field(default_factory=lambda: list(CONVERT_TYPES))
    video_types: list[str] = field(default_factory=lambda: list(VIDEO_TYPES))
    videos: bool = True
    handling: str = "copy"
    duplicates: str = "skip"
    time_zone_policy: str = "local_wall_clock"
    file_undated: bool = True
    street_maps: bool = True
    overrides: dict[str, dict[str, str]] = field(default_factory=dict)
    other: dict[str, Any] = field(default_factory=dict)  # keys this qfoto does not know

    def for_kind(self, kind: str) -> tuple[str, str]:
        """How photos or videos are named and handled: the settings, unless overridden."""
        own = self.overrides.get(kind, {})
        return own.get("naming", self.naming), own.get("handling", self.handling)


def new(time_zone: str | None = None, **settings: Any) -> Config:
    """The settings of a new library."""
    strange = sorted(set(settings) - set(EXPLAINED))
    if strange:
        raise QfotoError(f"There is no setting {strange[0]!r}. There are: {', '.join(EXPLAINED)}.")
    zone = time_zone or computer_time_zone()
    config = Config(library_id=str(uuid.uuid4()), time_zone=zone, **settings)
    _check(Path("library.yaml"), config)
    return config


def computer_time_zone() -> str:
    """The name of this computer's time zone, such as Europe/Lisbon; UTC when it cannot be told."""
    candidates = [os.environ.get("TZ", "").lstrip(":")]
    try:
        candidates.append(os.path.realpath("/etc/localtime").split("zoneinfo/", 1)[1])
    except IndexError:
        pass
    for name in candidates:
        if name and _is_zone(name):
            return name
    return "UTC"


def _is_zone(name: object) -> bool:
    try:
        ZoneInfo(str(name))
    except Exception:  # (ZoneInfo raises several kinds, by what is wrong with the name)
        return False
    return True


def read(path: Path) -> Config:
    """The settings in a file; what it leaves out takes the default."""
    try:
        raw = yaml.safe_load(path.read_text("utf-8"))
    except yaml.YAMLError as error:
        raise QfotoError(f"{path} (library.yaml) cannot be read: {error}") from error
    if not isinstance(raw, dict):
        raise QfotoError(f"{path} (library.yaml) should be a list of settings, each `name: value`.")
    known = {f.name for f in fields(Config)} - {"other"}
    settings = {key: value for key, value in raw.items() if key in known and value is not None}
    settings.setdefault("library_id", str(uuid.uuid4()))
    settings.setdefault("time_zone", computer_time_zone())
    config = Config(**settings)
    config.other = {key: value for key, value in raw.items() if key not in known}
    config.config_version = VERSION
    _check(path, config)
    return config


def _check(path: Path, config: Config) -> None:
    def refuse(key: str, should: str) -> None:
        raise QfotoError(f"{path}: `{key}` should be {should}, and is {getattr(config, key)!r}.")

    for key, choices in CHOICES.items():
        if getattr(config, key) not in choices:
            refuse(key, " or ".join(choices))
    for key in ("photo_types", "convert_types", "video_types"):
        value = getattr(config, key)
        if not isinstance(value, list) or not all(isinstance(one, str) for one in value):
            refuse(key, "a list, such as [jpg, png]")
        setattr(config, key, [one.lower().lstrip(".") for one in value])
    for key in ("photo_folder", "video_folder"):
        folder = PurePosixPath(str(getattr(config, key)))
        if folder.is_absolute() or ".." in folder.parts:
            refuse(key, "a folder inside the Master Folder")
    if config.month_language not in MONTHS:
        refuse("month_language", "one of " + ", ".join(sorted(MONTHS)))
    if not _is_zone(config.time_zone):
        refuse("time_zone", "a time zone's name, such as Europe/Lisbon")
    for key in ("videos", "file_undated", "street_maps"):
        if not isinstance(getattr(config, key), bool):
            refuse(key, "true or false")
    if not isinstance(config.overrides, dict):
        refuse("overrides", "settings for `video`")


def write(path: Path, config: Config) -> None:
    """Write every setting, each with what it means."""
    lines = ["# The settings of this photo library, kept by qfoto. Change them with care.", ""]
    for item in fields(Config):
        if item.name != "other":
            lines.append(f"# {EXPLAINED[item.name]}")
            lines.append(_line(item.name, getattr(config, item.name)))
    if config.other:
        lines += ["", "# kept for another program"]
        lines += [_line(key, value) for key, value in config.other.items()]
    write_text(path, "\n".join(lines) + "\n")


END = "\n...\n"  # what YAML adds after a single value


def _line(key: str, value: Any) -> str:
    text = str(yaml.safe_dump(value, allow_unicode=True, default_flow_style=True, width=1000))
    return f"{key}: {text.removesuffix(END).rstrip()}"
