"""What is found of a vault of videos in the box's find box (Istanbul/QVideo, D36): each artist and title of entertainment;
each person, subject, title and day of home videos (see `caixa.vaults.find`)."""

from __future__ import annotations

from collections import Counter
from datetime import date
from functools import partial
from typing import Any, Iterable
from urllib.parse import quote

from caixa.vaults import find
from caixa.vaults.find import In
from caixa.vaults.names import listed, plural
from caixa.video import VIDEO


def found(one: In) -> Iterable[dict[str, Any]]:
    commands, vault = one.kind.commands, one.vault
    videos = commands.videos(vault)
    if one.held.centre == "artist":
        for artist in commands.artists(vault):
            yield {
                "n": artist.name, "k": "artist", "h": one.there(artist.link), "s": one.under(plural(artist.videos, "video", "videos")),
                "a": [name for name in artist.names if name != artist.name],
            }  # fmt: skip
    else:
        for tag in commands.tags(vault):
            yield {
                "n": tag.name, "k": "person" if tag.kind == "person" else "subject", "h": one.there(tag.link),
                "s": one.under(plural(tag.videos, "video", "videos")), "a": [name for name in tag.names if name != tag.name],
            }  # fmt: skip
        days = Counter(video.date for video in videos if len(video.date or "") == 10)
        for day, many in days.items():
            yield {
                "n": written(day), "k": "day", "h": one.there(f"#day={quote(day)}"), "s": one.under(plural(many, "video", "videos")), "a": [day],
            }  # fmt: skip
    for video in videos:
        whose = video.by or (*video.people, *video.subjects, *video.tags)
        if title := video.title or video.caption:
            yield {
                "n": title, "k": "video", "h": one.there(video.link), "w": listed(whose), "s": one.under((video.date or "")[:4]),
            }  # fmt: skip


def written(day: str) -> str:
    """A day as a person writes it: 4 July 2004."""
    said = date.fromisoformat(day)
    return f"{said.day} {said:%B} {said.year}"


rows = partial(find.rows_of, VIDEO, found=found)

__all__ = ["found", "rows", "written"]
