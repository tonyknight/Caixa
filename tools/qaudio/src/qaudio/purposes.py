"""What a vault is for: its `purpose.yaml` (D8).

A purpose is a description, not a program: what stands in the centre, where files go, what the page
offers, how it plays and what is looked up. A vault carries its own copy, so that it can be understood
without qaudio.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from qaudio.errors import QaudioError

FILE = "purpose.yaml"
NAMES = ("music", "spoken")  # those that come with qaudio

VALUES = {"various", "artist", "album", "show", "year", "date", "disc", "track", "title", "file"}
CENTRES = ("artist", "show")
VIEWS = {
    "artists", "albums", "songs", "genres", "decades", "years", "shows", "episodes", "stations", "playlists",
}  # fmt: skip
COLUMNS = {
    "track", "title", "artist", "album", "year", "date", "genre", "show", "station", "length", "plays", "stars",
    "heard", "added", "composer", "format",
}  # fmt: skip
PLAY = {"even_volume": True, "go_on": False, "speeds": False}
LOOKED_UP = ("artist", "album", "show")
FIELD = re.compile(r"\{(\w+)\}")


@dataclass(frozen=True)
class Purpose:
    purpose: str
    title: str
    centre: str
    words: dict[str, tuple[str, str]]  # one, and several
    filing: tuple[str, ...]
    views: tuple[str, ...]
    columns: tuple[str, ...]
    play: dict[str, bool]
    look_up: tuple[str, ...]


def text(name: str) -> str:
    """The description that comes with qaudio, as a vault gets it."""
    if name not in NAMES:
        raise QaudioError(f"There is no purpose {name!r}. There are: {', '.join(NAMES)}.")
    return (resources.files("qaudio") / "data" / "purposes" / f"{name}.yaml").read_text("utf-8")


def read(path: Path) -> Purpose:
    """The purpose of a vault."""
    return parse(path.read_text("utf-8"), path)


def known(name: str) -> Purpose:
    return parse(text(name), Path(f"{name}.yaml"))


def parse(content: str, path: Path) -> Purpose:
    def refuse(what: str) -> QaudioError:
        return QaudioError(f"{path}: {what}")

    try:
        raw: Any = yaml.safe_load(content)
    except yaml.YAMLError as error:
        raise refuse(f"this cannot be read: {error}") from error
    if not isinstance(raw, dict):
        raise refuse("this should be a list of `name: value`.")

    def names(key: str, allowed: set[str]) -> tuple[str, ...]:
        value = raw.get(key)
        if not isinstance(value, list) or not value:
            raise refuse(f"`{key}` should be a list, such as [{', '.join(sorted(allowed)[:3])}].")
        for one in value:
            if one not in allowed:
                raise refuse(f"`{key}` has {one!r}. It can have: {', '.join(sorted(allowed))}.")
        return tuple(value)

    for key in ("purpose", "title"):
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            raise refuse(f"`{key}` is missing.")
    if raw.get("centre") not in CENTRES:
        raise refuse(f"`centre` should be {' or '.join(CENTRES)}, and is {raw.get('centre')!r}.")
    words = raw.get("words")
    if not isinstance(words, dict) or not {"centre", "recording"} <= set(words):
        raise refuse("`words` should say what `centre` and `recording` are called.")
    for key, value in words.items():
        if not isinstance(value, list) or len(value) != 2:
            raise refuse(
                f"`words: {key}` should be the word for one and for several: [song, songs]."
            )
    filing = raw.get("filing")
    if not isinstance(filing, list) or not filing:
        raise refuse("`filing` should be a list of places, the best first.")
    for place in filing:
        problem = _wrong(place)
        if problem:
            raise refuse(f"`filing`: {problem}: {place}")
    if set(FIELD.findall(filing[-1])) != {"file"}:
        raise refuse("`filing`: the last place needs {file} alone, so that every file has one.")
    play = raw.get("play") or {}
    if not isinstance(play, dict) or any(not isinstance(one, bool) for one in play.values()):
        raise refuse("`play` should be a list of `name: true` or `name: false`.")
    look_up = raw.get("look_up")
    return Purpose(
        purpose=raw["purpose"],
        title=raw["title"],
        centre=raw["centre"],
        words={key: (str(one), str(several)) for key, (one, several) in words.items()},
        filing=tuple(filing),
        views=names("views", VIEWS),
        columns=names("columns", COLUMNS),
        play={**PLAY, **play},
        look_up=() if look_up in (None, []) else names("look_up", set(LOOKED_UP)),
    )


def _wrong(place: object) -> str | None:
    """What is wrong with a place in `filing`."""
    if not isinstance(place, str):
        return "this should be text in quotes"
    for field in FIELD.findall(place):
        if field not in VALUES:
            return f"there is no {{{field}}}; there are {', '.join(sorted(VALUES))}"
    depth = 0
    for sign in place:
        depth += {"[": 1, "]": -1}.get(sign, 0)
        if depth < 0 or (depth and sign == "/"):
            return "each [ needs a ] in the same folder or name"
    if depth:
        return "a [ has no ]"
    if place.startswith("/") or ".." in place.split("/"):
        return "this leads out of the vault"
    return None
