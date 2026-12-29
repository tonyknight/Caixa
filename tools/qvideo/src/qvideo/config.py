"""The settings of a vault, `.qvideo/vault.yaml`.

A person can read the file without qvideo: every key is written, the defaults too, each with what it
means. Keys qvideo does not know are kept.
"""

from __future__ import annotations

import os
import re
import uuid
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

from qvideo.errors import QvideoError
from qvideo.files import write_text

FILE = "vault.yaml"
VERSION = 1

EXPLAINED = {
    "config_version": "the form of this file",
    "vault_id": "the same as cx_vault.vault_id in the database",
    "app": "the program that keeps this vault",
    "in_place": "true: another program keeps this folder, and nothing in it is moved",
    "handling": "copy: leave videos where they came from too; move: do not",
    "file_unsorted": "true: a scan files what is in Unsorted or Undated once its name says where it belongs",
    "look_up": "on: ask MusicBrainz, Wikipedia and others about artists; off: ask no one. Nobody is ever asked about home videos",
    "language": "the language of the texts that are looked up, else English",
    "loudness": "how loud everything is played where the purpose wants it even, in LUFS",
    "time_zone": "for videos that only say the time in UTC, such as Europe/Lisbon",
}


@dataclass
class Config:
    vault_id: str
    config_version: int = VERSION
    app: str = "qvideo"
    in_place: bool = False
    handling: str = "copy"
    file_unsorted: bool = True
    look_up: bool = True
    language: str = "en"
    loudness: float = -18.0
    time_zone: str = "UTC"
    other: dict[str, Any] = field(default_factory=dict)  # keys this qvideo does not know


def new(**settings: Any) -> Config:
    """The settings of a new vault."""
    strange = sorted(set(settings) - set(EXPLAINED))
    if strange:
        raise QvideoError(f"There is no setting {strange[0]!r}. There are: {', '.join(EXPLAINED)}.")
    settings.setdefault("time_zone", computer_time_zone())
    config = Config(vault_id=str(uuid.uuid4()), **settings)
    _check(Path(FILE), config)
    return config


def computer_time_zone() -> str:
    """The name of this computer's time zone, such as Europe/Lisbon; UTC when it cannot be told."""
    candidates = [os.environ.get("TZ", "").lstrip(":")]
    try:
        candidates.append(os.path.realpath("/etc/localtime").split("zoneinfo/", 1)[1])
    except IndexError:
        pass
    return next((name for name in candidates if name and _is_zone(name)), "UTC")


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
        raise QvideoError(f"{path} cannot be read: {error}") from error
    if not isinstance(raw, dict):
        raise QvideoError(f"{path} should be a list of settings, each `name: value`.")
    known = {item.name for item in fields(Config)} - {"other"}
    settings = {key: value for key, value in raw.items() if key in known and value is not None}
    settings.setdefault("vault_id", str(uuid.uuid4()))
    settings.setdefault("time_zone", computer_time_zone())
    config = Config(**settings)
    config.other = {key: value for key, value in raw.items() if key not in known}
    config.config_version = VERSION
    _check(path, config)
    return config


def _check(path: Path, config: Config) -> None:
    def refuse(key: str, should: str) -> None:
        raise QvideoError(f"{path}: `{key}` should be {should}, and is {getattr(config, key)!r}.")

    if config.handling not in ("copy", "move"):
        refuse("handling", "copy or move")
    for key in ("in_place", "file_unsorted"):
        if not isinstance(getattr(config, key), bool):
            refuse(key, "true or false")
    if not isinstance(config.look_up, bool):
        refuse("look_up", "on or off")
    if not isinstance(config.language, str) or not re.fullmatch(r"[a-z]{2,3}", config.language):
        refuse("language", "the short name of a language, such as en or pt")
    if isinstance(config.loudness, bool) or not isinstance(config.loudness, (int, float)):
        refuse("loudness", "a number, such as -18")
    if not -40 <= config.loudness <= -5:
        refuse("loudness", "between -40 and -5")
    if not _is_zone(config.time_zone):
        refuse("time_zone", "a time zone's name, such as Europe/Lisbon")


def write(path: Path, config: Config) -> None:
    """Write every setting, each with what it means."""
    lines = ["# The settings of this vault, kept by qvideo. Change them with care.", ""]
    for item in fields(Config):
        if item.name != "other":
            value = getattr(config, item.name)
            lines.append(f"# {EXPLAINED[item.name]}")
            if item.name == "look_up":
                lines.append(f"look_up: {'on' if value else 'off'}")
            else:
                lines.append(_line(item.name, value))
    if config.other:
        lines += ["", "# kept for another program"]
        lines += [_line(key, value) for key, value in config.other.items()]
    write_text(path, "\n".join(lines) + "\n")


END = "\n...\n"  # what YAML adds after a single value


def _line(key: str, value: Any) -> str:
    text = str(yaml.safe_dump(value, allow_unicode=True, default_flow_style=True, width=1000))
    return f"{key}: {text.removesuffix(END).rstrip()}"
