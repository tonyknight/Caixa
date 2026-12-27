"""Looking up artists, shows and albums (D23 to D27, R9; Rules, section 14).

    looking = LookingUp(vault)     # who is new, and what a source still owes
    looking.begin()                # asks, while the vault can be worked on
    report = looking.finish()      # waits for the rest

Some threads ask MusicBrainz, which may be asked once a second: while one waits for its answer, the next one asks.
Others ask the other sources. None of them touches the database. What was found for one is kept at once, so whatever
is stopped goes on where it was.
"""

from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from qaudio.lookup import asking, found, pictures, texts, who, wikidata
from qaudio.lookup.asking import Asker, NoAnswer, Stopped
from qaudio.lookup.matching import Wanted, page_of
from qaudio.lookup.missing import WHY, Missing
from qaudio.lookup.missing import missing as _missing
from qaudio.lookup.wanted import wanted
from qaudio.reading import Cancelled, Progress, never
from qaudio.vault import Vault

WORKERS = 6  # that ask the others; how many ask one source at once is less (asking.py)
SHORT = 0.2  # seconds until it is seen that someone wants to stop
OFTEN = 60.0  # seconds between two times that what was found is shown meanwhile, at least
PART = 10  # and that takes one part in so many of the time, at most


@dataclass
class Report:
    found: int = 0
    to_check: int = 0
    nobody: int = 0
    together: int = 0  # who are several people
    waiting: int = 0  # that could not be asked about, or not of everyone
    troubles: dict[str, str] = field(
        default_factory=dict
    )  # the sources that did not answer, and why
    odd: dict[str, str] = field(
        default_factory=dict
    )  # of whom an answer made no sense, and what happened
    stopped: bool = False


@dataclass
class _Task:
    wanted: Wanted
    said: dict[str, Any] | None = None  # what is known already: only the texts are missing


class LookingUp:
    def __init__(
        self, vault: Vault, *, again: bool = False, asker: Asker | None = None, only: tuple[str, str] | None = None
    ) -> None:  # fmt: skip
        """`again`: also what is known already. `only`: the kind and the key of the one who is asked about."""
        self.vault, self.again = vault, again
        self.language = vault.config.language
        self.tasks = [
            task for one in wanted(vault) if only in (None, (one.kind, one.key)) and (task := self._task(one, again))
        ] if vault.config.look_up else []  # fmt: skip
        self.ask = asker or Asker()
        self.report = Report()
        self.done = 0
        self._results: queue.SimpleQueue[dict[str, Any] | None] = queue.SimpleQueue()
        self._first: queue.SimpleQueue[_Task] = queue.SimpleQueue()  # to ask MusicBrainz about
        self._others: queue.SimpleQueue[_Task] = queue.SimpleQueue()
        self._begun = False
        self._keeping = threading.Lock()  # held by who changes the files of what was found

    def __bool__(self) -> bool:
        return bool(self.tasks)

    def _task(self, one: Wanted, again: bool) -> _Task | None:
        """What is to be asked about one; None: nothing."""
        said = None if again else found.read(found.path(self.vault, one.kind, one.key))
        if (
            said is None
            or said["asked_as"] != (one.number or one.entity)
            or {album.key for album in one.albums} - set(said["albums"])
            or self._untold(one, said)
        ):
            return _Task(one)
        return _Task(one, said) if self._owed(one, said) else None

    def _untold(self, one: Wanted, said: dict[str, Any]) -> bool:
        """Whether an artist's songs may tell more: an older qaudio did not ask about them, or there are others now."""
        if one.kind != "artist" or one.entity:
            return False
        if said["state"] != "found":
            return "records" not in said or bool(set(one.songs) - set(said.get("songs", ())))
        return "records" not in said and not pictures.has_any(one)

    def _owed(self, one: Wanted, said: dict[str, Any]) -> bool:
        """Whether the sources beside MusicBrainz are to be asked again."""
        if "left" in said or said["state"] != "found":
            return "left" in said
        more = one.kind != "album" and said.get("ways", 1) < texts.WAYS
        return said.get("language") != self.language or (
            more and "wikidata" in said and "picture" not in said
        )

    @property
    def seconds(self) -> int:
        """How long it takes, at least: three questions to MusicBrainz for each who is new, or two without an album here; and
        one second for the rest."""
        return sum(1 if task.said else 3 if task.wanted.albums else 2 for task in self.tasks)

    def begin(self) -> None:
        """Start asking. Threads that end with the program: one may be waiting for an answer."""
        self._begun = True
        first = 0
        for task in self.tasks:
            of_musicbrainz = task.said is None and not (task.wanted.kind == "show" or task.wanted.entity)  # fmt: skip
            (self._first if of_musicbrainz else self._others).put(task)
            first += of_musicbrainz
        for _ in range(min(self.ask.sources["MusicBrainz"].at_once, first)):
            threading.Thread(target=self._ask_musicbrainz, daemon=True).start()
        for _ in range(min(WORKERS, len(self.tasks))):
            threading.Thread(target=self._ask_others, daemon=True).start()

    def stop(self) -> None:
        """Begin nothing more. What was found is kept."""
        self.ask.stop()

    def finish(
        self, *, progress: Progress | None = None, cancelled: Cancelled = never, meanwhile: Callable[[], object] | None = None
    ) -> Report:  # fmt: skip
        """Wait until everything is asked, or until it is cancelled. `meanwhile` puts what was found so far into the vault: it
        is called now and then when there is more of it, in this thread, and no file of what was found changes under it.
        """
        if not self._begun:
            self.begin()
        shown, due = 0, time.monotonic()
        while self.done < len(self.tasks):
            if cancelled():
                self.stop()
            if self.ask.stopping.is_set():
                self.report.stopped = True
                break
            try:
                said = self._results.get(timeout=SHORT)
            except queue.Empty:
                continue
            self._count(said)
            if progress:
                progress("looking up", len(self.tasks), self.done, (said or {}).get("name", ""))
            if meanwhile and self.report.found > shown and (now := time.monotonic()) >= due:
                with self._keeping:
                    meanwhile()
                shown, took = self.report.found, time.monotonic() - now
                due = now + max(OFTEN, PART * took)
        while not self._results.empty():
            self._count(self._results.get())
        self.report.troubles = self.ask.troubles()
        return self.report

    def _count(self, said: dict[str, Any] | None) -> None:
        self.done += 1
        report, state = self.report, (said or {}).get("state")
        report.found += state == "found"
        report.to_check += state == "check"
        report.nobody += state == "nobody"
        report.together += state == "together"
        report.waiting += said is None or "left" in said

    # --- in the threads ---

    def _ask_musicbrainz(self) -> None:
        while True:
            try:
                task = self._first.get_nowait()
            except queue.Empty:
                return
            try:
                ask = who.album if task.wanted.kind == "album" else who.artist
                task.said = ask(self.ask, task.wanted)
            except Stopped:
                return
            except Exception as error:
                self._failed(task, error)
                continue
            self._others.put(task)

    def _ask_others(self) -> None:
        while True:
            try:
                task = self._others.get(timeout=SHORT)
            except queue.Empty:
                if self.ask.stopping.is_set() or self.done >= len(self.tasks):
                    return
                continue
            try:
                self._results.put(self._rest(task))
            except Stopped:
                return
            except Exception as error:
                self._failed(task, error)

    def _failed(self, task: _Task, error: Exception) -> None:
        """Whatever it is, the others are asked about, and this one the next time."""
        if not isinstance(error, NoAnswer):
            self.report.odd[task.wanted.name] = f"{type(error).__name__}: {error}"
        self._results.put(None)

    def _rest(self, task: _Task) -> dict[str, Any]:
        said = task.said
        file = found.path(self.vault, task.wanted.kind, task.wanted.key)
        before = found.read(file) or {}
        if said is None:
            one = task.wanted
            ask = wikidata.show if one.kind == "show" else None
            said = ask(self.ask, one, texts.languages(self.language)) if ask else who.artist(self.ask, one)  # fmt: skip
        if said["state"] == "found":
            texts.fill(self.ask, said, self.language)
        pictures.fetch(self.ask, self.vault, task.wanted, said, before, self.again)
        with self._keeping:  # what is in the vault may have been written meanwhile
            before = found.read(file) or {}
            return found.write(self.vault, task.wanted, said, before, self.again)


def to_check(vault: Vault) -> list[tuple[Wanted, dict[str, Any]]]:
    """Those of whom only the owner can say who they are, with the candidates."""
    all = ((one, found.read(found.path(vault, one.kind, one.key))) for one in wanted(vault))
    return [(one, said) for one, said in all if said and said["state"] == "check" and not one.chosen]  # fmt: skip


def missing(vault: Vault) -> list[Missing]:
    """Those without a photo or without a text, by the alphabet, and why."""
    owed = {(task.wanted.kind, task.wanted.key): task.said is None for task in LookingUp(vault).tasks}  # fmt: skip
    return _missing(vault, owed)


__all__ = [
    "WHY",
    "LookingUp",
    "Missing",
    "Report",
    "Wanted",
    "asking",
    "found",
    "missing",
    "page_of",
    "to_check",
]
