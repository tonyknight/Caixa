"""Looking up artists (R8; Rules, section 15).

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

from qvideo.lookup import asking, found, pictures, texts, who
from qvideo.lookup.asking import Asker, NoAnswer, Stopped
from qvideo.lookup.matching import Wanted, page_of
from qvideo.lookup.missing import WHY, Missing
from qvideo.lookup.missing import missing as _missing
from qvideo.lookup.wanted import wanted
from qvideo.reading import Cancelled, Progress, never
from qvideo.vault import Vault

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
    # The sources that did not answer, and why; and of whom an answer made no sense, and what happened
    troubles: dict[str, str] = field(default_factory=dict)
    odd: dict[str, str] = field(default_factory=dict)
    stopped: bool = False


@dataclass
class _Task:
    wanted: Wanted
    said: dict[str, Any] | None = None  # what is known already: only the texts are missing


class LookingUp:
    def __init__(self, vault: Vault, *, again: bool = False, asker: Asker | None = None, only: str | None = None) -> None:  # fmt: skip
        """`again`: also what is known already. `only`: the key of the one who is asked about."""
        self.vault, self.again = vault, again
        self.language = vault.config.language
        everyone = wanted(vault) if vault.config.look_up else []
        self.tasks = [task for one in everyone if only in (None, one.key) and (task := self._task(one, again))]  # fmt: skip
        self.ask = asker or Asker()
        self.report = Report()
        self.done = 0
        self.written = 0  # about.md files, meanwhile
        self._results: queue.SimpleQueue[dict[str, Any] | None] = queue.SimpleQueue()
        self._first: queue.SimpleQueue[_Task] = queue.SimpleQueue()  # to ask MusicBrainz about
        self._others: queue.SimpleQueue[_Task] = queue.SimpleQueue()
        self._begun = False
        self._keeping = threading.Lock()  # held by who changes the files of what was found

    def __bool__(self) -> bool:
        return bool(self.tasks)

    def _task(self, one: Wanted, again: bool) -> _Task | None:
        """What is to be asked about one; None: nothing."""
        said = None if again else found.read(found.path(self.vault, one.key))
        if said is None or said["asked_as"] != (one.number or one.entity):
            return _Task(one)
        if said["state"] == "found":
            owed = "left" in said or said.get("language") != self.language
            return _Task(one, said) if owed else None
        return (
            _Task(one) if set(one.songs) - set(said.get("songs", ())) else None
        )  # (these may tell)

    @property
    def seconds(self) -> int:
        """How long it takes, at least: two questions to MusicBrainz for each who is new, and one second for the rest."""
        return sum(1 if task.said else 2 for task in self.tasks)

    def begin(self) -> None:
        """Start asking. Threads that end with the program: one may be waiting for an answer."""
        self._begun = True
        first = 0
        for task in self.tasks:
            of_musicbrainz = task.said is None and not task.wanted.entity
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
        is called now and then when there is more of it, in this thread.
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
                self.show(meanwhile)
                shown, took = self.report.found, time.monotonic() - now
                due = now + max(OFTEN, PART * took)
        while not self._results.empty():
            self._count(self._results.get())
        self.report.troubles = self.ask.troubles()
        return self.report

    def show(self, meanwhile: Callable[[], object]) -> None:
        """Put what was found so far into the vault, while no file of what was found changes."""
        with self._keeping:
            meanwhile()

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
                task.said = who.artist(self.ask, task.wanted)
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
        one, file = task.wanted, found.path(self.vault, task.wanted.key)
        before = found.read(file) or {}
        said = who.artist(self.ask, one) if task.said is None else task.said
        if said["state"] == "found":
            texts.fill(self.ask, said, self.language)
        pictures.fetch(self.ask, self.vault, one, said, before, self.again)
        with self._keeping:  # what is in the vault may have been written meanwhile
            before = found.read(file) or {}
            return found.write(self.vault, one, said, before, self.again)


def to_check(vault: Vault) -> list[tuple[Wanted, dict[str, Any]]]:
    """Those of whom only the owner can say who they are, with the candidates."""
    all = ((one, found.read(found.path(vault, one.key))) for one in wanted(vault))
    return [(one, said) for one, said in all if said and said["state"] == "check" and not one.chosen]  # fmt: skip


def missing(vault: Vault) -> list[Missing]:
    """Those without a photo or without a text, by the alphabet, and why; nobody of a vault of home videos."""
    if "artist" not in vault.purpose.look_up:
        return []
    return _missing(vault, {task.wanted.key: task.said is None for task in LookingUp(vault).tasks})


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
