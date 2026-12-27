"""Made-up sources: a server on this computer that answers as MusicBrainz, Wikidata, Wikipedia, Wikimedia
Commons and the Cover Art Archive do, about people who do not exist.

What a question may contain is checked strictly, so that a wrong one fails here and not with the real ones.
"""

from __future__ import annotations

import gzip
import io
import json
import re
import threading
import time
from dataclasses import dataclass, field, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import TracebackType
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from PIL import Image

from qaudio.lookup.asking import SOURCES, Source


def number(kind: int, one: int) -> str:
    return f"{str(kind) * 8}-0000-4000-8000-{one:012d}"


@dataclass
class Artist:
    """Someone at the made-up MusicBrainz."""

    id: str
    name: str
    albums: list[dict[str, Any]] = field(default_factory=list)
    also: list[str] = field(default_factory=list)  # other names
    more: dict[str, Any] = field(default_factory=dict)  # as MusicBrainz writes it
    relations: list[dict[str, Any]] = field(default_factory=list)


def album(one: int, title: str, first: str = "", kind: str = "Album", page: str = "", **more: Any) -> dict[str, Any]:  # fmt: skip
    links = [link("wikidata", f"https://www.wikidata.org/wiki/{page}")] if page else []
    return {"id": number(3, one), "title": title, "first-release-date": first, "primary-type": kind,
            "secondary-types": [], "disambiguation": "", "genres": [], "relations": links, **more}  # fmt: skip


def link(kind: str, address: str) -> dict[str, Any]:
    return {"type": kind, "direction": "forward", "ended": False, "target-type": "url", "url": {"id": number(9, 1), "resource": address}}  # fmt: skip


def sung(title: str, artists: list[Artist], records: list[dict[str, Any]]) -> dict[str, Any]:
    """A recording, as a search answers: who it is by, and what it came out on. `by` of a record: who that is by, when they are others."""
    credit = [{"name": one.name, "joinphrase": " & " if one is not artists[-1] else "",
               "artist": {"id": one.id, "name": one.name, "aliases": [{"name": also} for also in one.also]}} for one in artists]  # fmt: skip
    releases = []
    for one in records:
        by = one.pop("by", None)
        group = {key: one[key] for key in ("id", "title", "primary-type")}
        if one["secondary-types"]:
            group["secondary-types"] = one["secondary-types"]
        releases.append({
            "id": number(8, len(releases)), "title": one["title"], "status": "Official", "date": one["first-release-date"],
            "release-group": group, **({"artist-credit": [{"name": name, "artist": {"id": _number_of(name, artists), "name": name}} for name in by]} if by else {}),
        })  # fmt: skip
    return {"id": number(7, 1), "score": 100, "title": title, "artist-credit": credit, "releases": releases}  # fmt: skip


def _number_of(name: str, artists: list[Artist]) -> str:
    return next((one.id for one in artists if one.name == name), number(7, len(name)))


@dataclass
class Asked:
    at: float
    source: str
    path: str
    given: dict[str, str]
    who: str


class MadeUp:
    """The sources, for as long as `with` lasts."""

    def __init__(self) -> None:
        self.artists: dict[str, Artist] = {}
        self.songs: list[dict[str, Any]] = []  # recordings, made by `sung`
        self.moved: dict[str, str] = {}  # numbers that became another
        self.entities: dict[str, dict[str, Any]] = {}  # at Wikidata
        self.articles: dict[tuple[str, str], str] = {}  # by language and title
        self.shown: dict[tuple[str, str], str] = {}  # the picture of each, when it is free
        self.pictures: dict[str, dict[str, str]] = {}  # at Commons, what is said of each
        self.covers: set[str] = set()  # of which groups there is one
        self.asked: list[Asked] = []
        # What a source does instead: a status, "slow", "cut", "nonsense", or a list of these for one question each
        self.trouble: dict[str, Any] = {}
        self.later: dict[str, str] = {}  # `Retry-After`, by source
        self._guard = threading.Lock()

    def add(self, *artists: Artist) -> None:
        self.artists.update({one.id: one for one in artists})

    def of(self, source: str) -> list[Asked]:
        return [one for one in self.asked if one.source == source]

    def __enter__(self) -> MadeUp:
        made = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                made._answer(self)

            def log_message(self, *said: Any) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        here = {
            "MusicBrainz": "/musicbrainz/ws/2/",
            "Wikidata": "/wikidata/w/api.php",
            "Wikipedia": "/wikipedia/{language}/w/api.php",
            "Wikimedia Commons": "/commons/w/api.php",
            "Cover Art Archive": "/covers/",
            "pictures": "",
        }
        self.sources: dict[str, Source] = {
            name: replace(one, address=self.base + here[name], pace=0.02 if one.pace else 0)
            for name, one in SOURCES.items()
        }
        return self

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None) -> None:  # fmt: skip
        self.server.shutdown()
        self.server.server_close()

    # --- answering ---

    def _answer(self, to: BaseHTTPRequestHandler) -> None:
        said = urlsplit(to.path)
        first, _, path = said.path.lstrip("/").partition("/")
        source = {
            "musicbrainz": "MusicBrainz", "wikidata": "Wikidata", "wikipedia": "Wikipedia",
            "commons": "Wikimedia Commons", "covers": "Cover Art Archive", "pictures": "pictures",
        }[first]  # fmt: skip
        given = {name: values[-1] for name, values in parse_qs(said.query, keep_blank_values=True, strict_parsing=bool(said.query)).items()}  # fmt: skip
        with self._guard:
            self.asked.append(Asked(time.monotonic(), source, unquote(path), given, to.headers["User-Agent"]))  # fmt: skip
            trouble = self.trouble.get(source)
            if isinstance(trouble, list):
                trouble = trouble.pop(0) if trouble else None
        if trouble == "slow":
            time.sleep(1)
        if isinstance(trouble, int):
            return self._send(to, trouble, b"no", later=self.later.get(source))
        if trouble == "nonsense":
            return self._send(to, 200, b"<html>Try again</html>")
        try:
            status, content = getattr(self, f"_{first}")(unquote(path), dict(given))
        except (AssertionError, KeyError) as error:
            print(f"The made-up {source} does not understand {to.path}: {error!r}")
            return self._send(to, 400, b"{}")
        body = content if isinstance(content, bytes) else json.dumps(content).encode()
        self._send(to, status, body, cut=trouble == "cut")

    @staticmethod
    def _send(to: BaseHTTPRequestHandler, status: int, body: bytes, *, later: str | None = None, cut: bool = False) -> None:  # fmt: skip
        squeezed = "gzip" in to.headers.get("Accept-Encoding", "") and status == 200
        body = gzip.compress(body) if squeezed else body
        try:
            to.send_response(status)
            if squeezed:
                to.send_header("Content-Encoding", "gzip")
            if later:
                to.send_header("Retry-After", later)
            to.send_header("Content-Length", str(len(body)))
            to.end_headers()
            to.wfile.write(body[: len(body) // 2] if cut else body)
        except OSError:
            pass  # (it was tired of waiting)

    def _musicbrainz(self, path: str, given: dict[str, str]) -> tuple[int, Any]:
        assert given.pop("fmt") == "json"
        what = path.removeprefix("ws/2/").split("/")
        limit, offset = int(given.pop("limit", 25)), int(given.pop("offset", 0))
        assert 0 < limit <= 100
        if what == ["artist"]:
            query = given.pop("query")
            assert not given
            assert re.fullmatch(
                r'(artist|alias):"(?:[^"\\]|\\.)+"( OR (artist|alias):"(?:[^"\\]|\\.)+")*', query
            ), query
            words = set(
                re.findall(r"\w+", " ".join(re.findall(r':"((?:[^"\\]|\\.)+)"', query)).casefold())
            )
            near = [
                one
                for one in self.artists.values()
                if words & set(re.findall(r"\w+", " ".join([one.name, *one.also]).casefold()))
            ]
            found = [
                {
                    **self._artist(one),
                    "score": 100,
                    "aliases": [{"name": also, "sort-name": also} for also in one.also],
                }
                for one in near
            ]
            return 200, {
                "count": len(found),
                "offset": offset,
                "artists": found[offset : offset + limit],
            }
        text = r'"(?:[^"\\]|\\.)+"'
        if what == ["recording"]:
            asked = re.fullmatch(rf"artist:\(({text}(?: AND {text})*)\) AND recording:\(({text}(?: OR {text})*)\) AND status:official", given.pop("query"))  # fmt: skip
            assert asked and not given
            people, titles = ([_heard(one) for one in re.findall(text, part)] for part in asked.groups())  # fmt: skip
            some = []
            for one in self.songs:
                credit = one["artist-credit"]
                named = _heard(" ".join(f"{it['name']} {it['joinphrase']} {' '.join(also['name'] for also in it['artist']['aliases'])}" for it in credit))  # fmt: skip
                if all(name in named for name in people) and any(title in _heard(one["title"]) for title in titles):  # fmt: skip
                    some.append(one)
            return 200, {"count": len(some), "offset": offset, "recordings": some[offset : offset + limit]}  # fmt: skip
        if what == ["release-group"] and "query" in given:
            asked = re.fullmatch(rf"arid:\(([0-9a-f-]{{36}}(?: OR [0-9a-f-]{{36}})*)\) AND releasegroup:\(({text}(?: OR {text})*)\)", given.pop("query"))  # fmt: skip
            assert asked and not given
            titles = [_heard(one) for one in re.findall(text, asked[2])]
            some = [
                {**{key: group[key] for key in ("id", "title", "first-release-date", "primary-type")}, "score": 100,
                 "artist-credit": [{"name": artist.name, "artist": {"id": artist.id, "name": artist.name}}]}
                for one in asked[1].split(" OR ") if (artist := self.artists.get(one))
                for group in artist.albums if any(title in _heard(group["title"]) for title in titles)
            ]  # fmt: skip
            return 200, {"count": len(some), "offset": offset, "release-groups": some[offset : offset + limit]}  # fmt: skip
        if what == ["release-group"]:
            who = given.pop("artist")
            known = {"url-rels", "genres", "tags", "artist-credits"}
            assert set(given.pop("inc", "").split()) <= known and not given
            if who not in self.artists:
                return 404, {"error": "Not Found"}
            groups = self.artists[who].albums
            return 200, {
                "release-group-count": len(groups),
                "release-group-offset": offset,
                "release-groups": groups[offset : offset + limit],
            }
        kind, one = what
        included = set(given.pop("inc", "").split())
        assert not given
        if kind == "artist":
            assert included <= {"url-rels", "artist-rels", "genres", "aliases", "tags"}
            one = self.moved.get(one, one)
            if one not in self.artists:
                return 404, {"error": "Not Found"}
            artist = self.artists[one]
            return 200, {**self._artist(artist), "relations": artist.relations}
        if kind == "release-group":
            assert included <= {"url-rels", "genres", "artist-credits"}
            for artist in self.artists.values():
                for group in artist.albums:
                    if group["id"] == one:
                        return 200, {
                            **group,
                            "artist-credit": [
                                {
                                    "name": artist.name,
                                    "joinphrase": "",
                                    "artist": self._artist(artist),
                                }
                            ],
                        }
            return 404, {"error": "Not Found"}
        raise AssertionError(path)

    @staticmethod
    def _artist(one: Artist) -> dict[str, Any]:
        return {
            "id": one.id,
            "name": one.name,
            "sort-name": one.name,
            "disambiguation": "",
            "type": None,
            "genres": [],
            **one.more,
        }

    def _wikidata(self, path: str, given: dict[str, str]) -> tuple[int, Any]:
        assert (
            path == "w/api.php"
            and given.pop("format") == "json"
            and given.pop("formatversion") == "2"
        )
        action = given.pop("action")
        if action == "wbsearchentities":
            said, language = given.pop("search"), given.pop("language")
            assert (
                given.pop("type") == "item"
                and int(given.pop("limit")) <= 50
                and given.pop("uselang", language)
                and not given
            )
            found = [
                {"id": one, "label": it["labels"].get(language, ""), "description": it.get("descriptions", {}).get("en", "")}
                for one, it in self.entities.items()
                if any(name.casefold().startswith(said.casefold()) for name in (*it["labels"].values(), *it.get("aliases", [])))
            ]  # fmt: skip
            return 200, {"search": found, "success": 1}
        assert action == "wbgetentities"
        ids, languages = given.pop("ids").split("|"), given.pop("languages", "en").split("|")
        props, sites = set(given.pop("props").split("|")), given.pop("sitefilter", "").split("|")
        assert (
            len(ids) <= 50
            and props <= {"labels", "aliases", "claims", "sitelinks", "descriptions"}
            and not given
        ), given
        entities = {}
        for one in ids:
            it = self.entities.get(one)
            if it is None:
                entities[one] = {"id": one, "missing": True}
                continue
            entities[one] = {"id": one, "type": "item"}
            if "labels" in props:
                entities[one]["labels"] = {
                    key: {"language": key, "value": value}
                    for key, value in it["labels"].items()
                    if key in languages
                }
            if "aliases" in props:
                entities[one]["aliases"] = {
                    "en": [{"language": "en", "value": value} for value in it.get("aliases", [])]
                }
            if "descriptions" in props:
                entities[one]["descriptions"] = {
                    key: {"language": key, "value": value}
                    for key, value in it.get("descriptions", {}).items()
                }
            if "claims" in props:
                entities[one]["claims"] = {
                    key: [_claim(value) for value in values]
                    for key, values in it.get("claims", {}).items()
                }
            if "sitelinks" in props:
                entities[one]["sitelinks"] = {
                    key: {"site": key, "title": value, "badges": []}
                    for key, value in it.get("pages", {}).items()
                    if key in sites
                }
        return 200, {"entities": entities, "success": 1}

    def _wikipedia(self, path: str, given: dict[str, str]) -> tuple[int, Any]:
        language, _, rest = path.partition("/")
        assert (
            rest == "w/api.php"
            and given.pop("format") == "json"
            and given.pop("formatversion") == "2"
        )
        assert given.pop("action") == "query" and set(given.pop("prop").split("|")) == {
            "extracts",
            "info",
            "pageimages",
        }
        assert given.pop("piprop") == "name" and given.pop("pilicense") == "free"
        assert given.pop("pilimit") == "max"
        assert (
            given.pop("exintro") == "1"
            and given.pop("explaintext") == "1"
            and given.pop("inprop") == "url"
        )
        assert given.pop("exlimit") == "max" and given.pop("redirects") == "1"
        titles = given.pop("titles").split("|")
        assert len(titles) <= 20 and not given, given
        pages: list[dict[str, Any]] = []
        for title in titles:
            text = self.articles.get((language, title))
            shown = self.shown.get((language, title))
            pages.append({"title": title, "missing": True} if text is None else {
                **({"pageimage": shown.replace(" ", "_")} if shown else {}),
                "pageid": 1, "ns": 0, "title": title, "extract": text, "lastrevid": 4711,
                "fullurl": f"https://{language}.wikipedia.org/wiki/{title.replace(' ', '_')}",
            })  # fmt: skip
        return 200, {"batchcomplete": True, "query": {"pages": pages}}

    def _commons(self, path: str, given: dict[str, str]) -> tuple[int, Any]:
        assert (
            path == "w/api.php"
            and given.pop("format") == "json"
            and given.pop("formatversion") == "2"
        )
        assert given.pop("action") == "query" and given.pop("prop") == "imageinfo"
        assert set(given.pop("iiprop").split("|")) == {"url", "extmetadata", "mime"} and int(
            given.pop("iiurlwidth")
        )
        given.pop("iiextmetadatafilter", None)
        titles = given.pop("titles").split("|")
        assert len(titles) <= 50 and not given and all(one.startswith("File:") for one in titles)
        pages: list[dict[str, Any]] = []
        for title in titles:
            said = self.pictures.get(title.removeprefix("File:"))
            address = f"{self.base}/pictures/{title.removeprefix('File:').replace(' ', '_')}"
            pages.append({"title": title, "missing": True} if said is None else {
                "title": title, "imageinfo": [{
                    "thumburl": address, "url": address, "mime": "image/jpeg",
                    "descriptionurl": f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}",
                    "extmetadata": {key: {"value": value, "source": "commons-desc-page"} for key, value in said.items()},
                }],
            })  # fmt: skip
        return 200, {"batchcomplete": True, "query": {"pages": pages}}

    def _covers(self, path: str, given: dict[str, str]) -> tuple[int, Any]:
        found = re.fullmatch(r"release-group/([0-9a-f-]{36})/front(-250|-500|-1200)?", path)
        assert found and not given
        return (200, picture(found[1])) if found[1] in self.covers else (404, b"")

    def _pictures(self, path: str, given: dict[str, str]) -> tuple[int, Any]:
        return (200, picture(path)) if path.replace("_", " ") in self.pictures else (404, b"")


def _heard(title: str) -> str:
    """A title as a search compares it: its words, whatever is between them."""
    return f" {' '.join(re.findall(r'[^\W_]+', title.casefold()))} "


def picture(name: str) -> bytes:
    """A picture of one colour, another for each name."""
    shade = sum(ord(one) * at for at, one in enumerate(name, start=1))
    made = io.BytesIO()
    Image.new("RGB", (640, 480), (shade % 256, shade // 7 % 256, shade // 49 % 256)).save(
        made, "JPEG"
    )
    return made.getvalue()


def _claim(value: str) -> dict[str, Any]:
    """`Q12` is another entity, `+1942` a time, anything else a text."""
    if re.fullmatch(r"Q\d+", value):
        said: Any = {"type": "wikibase-entityid", "value": {"entity-type": "item", "id": value}}
    elif value.startswith("+"):
        said = {"type": "time", "value": {"time": f"{value}-00-00T00:00:00Z", "precision": 9}}
    else:
        said = {"type": "string", "value": value}
    return {
        "mainsnak": {"snaktype": "value", "datavalue": said},
        "rank": "normal",
        "type": "statement",
    }
