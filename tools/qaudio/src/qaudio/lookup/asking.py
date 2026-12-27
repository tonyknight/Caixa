"""Asking the sources: who is asking, how often, and what happens when one is slow, refuses or is gone (R9).

A source that fails a few times in a row is left alone until qaudio is started again. So nothing here
ever stops an import; at worst a text is missing, and is asked for the next time.
"""

from __future__ import annotations

import errno
import gzip
import json
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field, replace
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Mapping

from qaudio import __version__

WHO = f"qaudio/{__version__} (+https://github.com/tonyknight/qaudio)"

TIMEOUT = 15.0  # seconds without a word
LONGEST = 90.0  # seconds for one answer
LARGEST = 40 * 1024 * 1024  # bytes
FAILS = 3  # in a row, and a source is left alone
PARTS = 10  # that one answer may come in
TRIES = 4  # for one question
WAIT = 2.0  # seconds before the second try; then twice that, and so on
TOO_MUCH = 2.5  # times that, at least, when a source says that it was asked too much
NO_WAY = (errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENETDOWN, errno.EHOSTDOWN)
MOST_WAIT = 120.0  # seconds: a source that asks for more is left alone


@dataclass(frozen=True)
class Source:
    name: str
    address: str  # `{language}` is that of the text
    pace: float = 0.0  # seconds from one question to the next
    at_once: int = 3  # questions under way
    fails: int = FAILS  # in a row, and it is left alone
    house: str = ""  # those of one house are asked as if they were one
    one_by_one: bool = False  # what it refuses is one thing, and not all of them


WIKIMEDIA: Any = {"house": "Wikimedia", "pace": 0.35, "at_once": 1}

SOURCES = {
    one.name: one
    for one in (
        # Once a second at most is what MusicBrainz asks of everyone; the rest is for two clocks that differ.
        # Its answers may take longer than that, so several are waited for; when it is gone they fail together, and
        # that counts as once.
        Source(
            "MusicBrainz", "https://musicbrainz.org/ws/2/", pace=1.05, at_once=4, fails=4 * FAILS
        ),
        # Wikimedia asks of programs: one question at a time, 200 a minute at most, and two files at a time.
        Source("Wikidata", "https://www.wikidata.org/w/api.php", **WIKIMEDIA),
        Source("Wikipedia", "https://{language}.wikipedia.org/w/api.php", **WIKIMEDIA),
        Source("Wikimedia Commons", "https://commons.wikimedia.org/w/api.php", **WIKIMEDIA),
        Source("Cover Art Archive", "https://coverartarchive.org/"),
        # Wherever one of the others says that a picture is, which is Wikimedia too.
        Source("pictures", "", pace=0.2, at_once=2, fails=2 * FAILS, one_by_one=True),
    )
}


class Stopped(Exception):
    """The one who started it wants to stop."""


class NoAnswer(Exception):
    """A source is slow, refuses, or is gone."""

    def __init__(self, source: str, why: str) -> None:
        super().__init__(f"{source}: {why}")
        self.source, self.why = source, why


class _Turn:
    """Whose turn it is to ask, in one house."""

    def __init__(self, at_once: int) -> None:
        self.room = threading.Semaphore(at_once)
        self.lock = threading.Lock()
        self.next = 0.0  # when it may be asked again


@dataclass
class _State:
    turn: _Turn
    fails: int = 0
    gone: bool = False  # whether it is left alone
    trouble: str = ""  # what was wrong the last time that it did not answer


class Asker:
    """Asks for several threads at once. `sources` can be others, for the tests."""

    def __init__(
        self,
        sources: Mapping[str, Source] | None = None,
        *,
        wait: float | None = None,
        timeout: float = TIMEOUT,
        longest: float = LONGEST,
    ) -> None:
        self.sources = {name: replace(one) for name, one in (sources or SOURCES).items()}
        self.wait = WAIT if wait is None else wait
        self.timeout, self.longest = timeout, longest
        self.stopping = threading.Event()
        turns = {one.house or name: _Turn(one.at_once) for name, one in self.sources.items()}
        self._states = {name: _State(turns[one.house or name]) for name, one in self.sources.items()}  # fmt: skip
        self._open = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=_certificates())
        ).open

    def stop(self) -> None:
        """Whoever is asking or waiting gets `Stopped`."""
        self.stopping.set()

    def troubles(self) -> dict[str, str]:
        """The sources that did not answer once or more, and why."""
        return {name: state.trouble for name, state in self._states.items() if state.trouble}

    def gone(self) -> list[str]:
        """Those that are left alone."""
        return [name for name, state in self._states.items() if state.gone]

    def json(self, source: str, path: str = "", wiki: str = "", **asked: str | int) -> Any:
        """What a source answers; None when it has no such thing."""
        base = self.sources[source].address.format(language=wiki)
        said = self.fetch(source, f"{base}{path}?{urllib.parse.urlencode(asked)}")
        if said is None:
            return None
        try:
            answer = json.loads(said)
        except ValueError as error:
            raise NoAnswer(source, "its answer cannot be read") from error
        if isinstance(answer, dict) and "error" in answer:  # (so a wiki says that it will not)
            raise NoAnswer(source, "it does not take the question")
        return answer

    def query(self, source: str, wiki: str = "", **asked: str | int) -> dict[str, Any]:
        """What a wiki says about some pages, all of it: it may give it in several parts."""
        pages: dict[str, dict[str, Any]] = {}
        moved: dict[str, str] = {}
        more: dict[str, Any] = {}
        for _ in range(PARTS):
            said = (
                self.json(
                    source,
                    wiki=wiki,
                    action="query",
                    format="json",
                    formatversion=2,
                    **{**asked, **more},
                )
                or {}
            )
            query = said.get("query") or {}
            for page in query.get("pages", []):
                pages.setdefault(page["title"], {}).update(page)
            for kind in ("normalized", "redirects"):
                moved.update({one["from"]: one["to"] for one in query.get(kind, [])})
            more = said.get("continue") or {}
            if not more:
                break
        titles = str(asked["titles"]).split("|")
        first = {title: moved.get(title, title) for title in titles}
        return {
            title: page
            for title, to in first.items()
            if (page := pages.get(moved.get(to, to))) and "missing" not in page
        }

    def fetch(self, source: str, address: str) -> bytes | None:
        """What is at an address; None when there is nothing."""
        if urllib.parse.urlsplit(address).scheme not in ("https", "http"):
            return None
        state, wait = self._states[source], self.wait
        with state.turn.room:
            for left in reversed(range(TRIES)):
                self._take_turn(source, state)
                try:
                    said = self._get(address)
                    state.fails = 0
                    return said
                except urllib.error.HTTPError as error:
                    error.close()
                    if error.code in (400, 404, 410):  # (it answers: there is no such thing)
                        state.fails = 0
                        return None
                    why = f"it answers {error.code}"
                    asked = _seconds(error.headers.get("Retry-After"))
                    if error.code not in (429, 500, 502, 503, 504) or (asked or 0) > MOST_WAIT:
                        all = error.code == 429 or not self.sources[source].one_by_one
                        raise self._failed(source, state, why, at_once=all) from error
                    if asked is None and error.code == 429:
                        asked = TOO_MUCH * self.wait
                    pause = max(wait, asked or 0)
                except (OSError, ValueError, EOFError) as error:  # (a timeout is an OSError)
                    why, pause = _why(error), wait
                    if _nowhere(error) and left < TRIES - 1:  # tried twice: there is no way to it
                        raise self._failed(source, state, why, at_once=True) from error
                if not left:
                    raise self._failed(source, state, why)
                with state.turn.lock:  # nobody asks it meanwhile
                    state.turn.next = max(state.turn.next, time.monotonic() + pause)
                wait *= 2
        raise AssertionError("not reached")

    def _take_turn(self, source: str, state: _State) -> None:
        """Wait until the source may be asked."""
        turn = state.turn
        while True:
            with turn.lock:
                if self.stopping.is_set():
                    raise Stopped
                if state.gone:
                    raise NoAnswer(source, state.trouble)
                now = time.monotonic()
                if now >= turn.next:
                    turn.next = now + self.sources[source].pace
                    return
                pause = turn.next - now
            self.stopping.wait(pause)

    def _failed(self, source: str, state: _State, why: str, at_once: bool = False) -> NoAnswer:
        with state.turn.lock:
            state.fails += 1
            state.trouble = why
            state.gone = state.gone or at_once or state.fails >= self.sources[source].fails
        return NoAnswer(source, why)

    def _get(self, address: str) -> bytes:
        asked = urllib.request.Request(
            address, headers={"User-Agent": WHO, "Accept-Encoding": "gzip"}
        )
        end = time.monotonic() + self.longest
        with self._open(asked, timeout=self.timeout) as answer:
            parts, size = [], 0
            while part := answer.read1(65536):
                parts.append(part)
                size += len(part)
                if self.stopping.is_set():
                    raise Stopped
                if time.monotonic() > end:
                    raise TimeoutError("it is too slow")
                if size > LARGEST:
                    raise ValueError("its answer is too large")
            if answer.length:
                raise OSError("its answer is cut off")
            said = b"".join(parts)
            return gzip.decompress(said) if answer.headers["Content-Encoding"] == "gzip" else said


def _nowhere(error: Exception) -> bool:
    """Whether this computer has no way to the source, such as without a network."""
    reason = getattr(error, "reason", error)
    return isinstance(reason, (socket.gaierror, ConnectionRefusedError)) or (
        isinstance(reason, OSError) and reason.errno in NO_WAY
    )


def _why(error: Exception) -> str:
    """In a few words."""
    reason: Any = getattr(error, "reason", None) or error
    if isinstance(reason, TimeoutError):
        return "it does not answer in time"
    if isinstance(reason, ssl.SSLCertVerificationError):
        return "its certificate cannot be checked"
    return str(getattr(reason, "strerror", None) or reason) or type(reason).__name__


def _seconds(said: str | None) -> float | None:
    """`Retry-After`: seconds, or a time."""
    if not said:
        return None
    try:
        return max(0.0, float(said))
    except ValueError:
        pass
    try:
        return max(0.0, parsedate_to_datetime(said).timestamp() - time.time())
    except ValueError:
        return None


def _certificates() -> ssl.SSLContext:
    """The computer's own. Python from python.org has none on a Mac until it is told; macOS keeps them here."""
    context = ssl.create_default_context()
    paths, own = ssl.get_default_verify_paths(), Path("/etc/ssl/cert.pem")
    if not paths.cafile and not paths.capath and own.is_file():
        context.load_verify_locations(own)
    return context
