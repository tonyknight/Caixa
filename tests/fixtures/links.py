"""Every page of a box that can be come to from its index, and every link that leads nowhere: `walk(start, read)`."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import quote, unquote, urljoin, urlsplit

from served_box import Browser

#: What stands after the # of these says what they show, and is no place on the page.
GALLERIES = ("Photos/index.html", "Video/index.html", "Audio/index.html")


class Links(HTMLParser):
    """What a page leads to or shows, and the places in it a link can name (the index has views)."""

    def __init__(self, page: str) -> None:
        super().__init__()
        self.found: list[str] = []
        self.places: set[str] = set()
        self.feed(page)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        for name, value in attrs:
            if name in ("href", "src", "poster") and value:
                self.found.append(value)
            elif name in ("id", "data-view") and value:
                self.places.add(value)


def walk(start: str, read: Callable[[str], Optional[bytes]]) -> tuple[dict[str, Links], list[str]]:
    """Every page that can be come to from `start`, and what is wrong: `read` gives a file of the box."""
    pages: dict[str, Links] = {}
    wrong, waiting, seen, named = [], [start], {start}, []
    while waiting:
        at = waiting.pop()
        said = read(at)
        if said is None:
            wrong.append(at)
            continue
        if not at.endswith(".html"):
            continue
        pages[at] = Links(said.decode("utf-8"))
        for link in pages[at].found:
            parts = urlsplit(link)
            if parts.scheme or parts.netloc:
                continue
            leads = unquote(urlsplit(urljoin("/" + quote(at), link.split("#")[0])).path)[1:]
            if parts.fragment:
                named.append((at, leads, unquote(parts.fragment)))
            if leads not in seen:
                seen.add(leads)
                waiting.append(leads)
    for at, leads, place in named:
        if leads in pages and leads not in GALLERIES and place not in pages[leads].places:
            wrong.append(f"{at}: {leads}#{place}")
    return pages, wrong


def from_folder(box: Path) -> tuple[dict[str, Links], list[str]]:
    """The box as it is opened from its folder."""
    return walk("index.html", lambda at: (box / at).read_bytes() if (box / at).is_file() else None)


def served(browser: Browser) -> tuple[dict[str, Links], list[str]]:
    """The box as Caixa serves it."""

    def read(at: str) -> Optional[bytes]:
        status, _, body = browser.ask("GET", "/box/" + quote(at))
        return body if status == 200 else None

    return walk("index.html", read)


__all__ = ["GALLERIES", "Links", "from_folder", "served", "walk"]
