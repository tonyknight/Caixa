"""Limits for a long run over documents (OCR, reading): how many it may start and for how long.

A run is "an hour tonight" or "the next fifty". `Limits.draw` wraps the items a job draws lazily and
counts those started; `reached` says why no further one should start (`documents` or `minutes`), and
is the `stop` callback of `caixa.parallel.in_parallel`, which asks before each new item. So a limit
never cuts a document short: those already running are finished and saved, and the rest keep their
status, so the next run takes them. `outcome` is what a run reports.
"""

from __future__ import annotations

import time
from typing import Callable, Iterable, Iterator, Optional, TypeVar

Item = TypeVar("Item")


class Limits:
    def __init__(
        self,
        max_minutes: Optional[float] = None,
        max_documents: Optional[int] = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_minutes = max_minutes if max_minutes and max_minutes > 0 else None
        self.max_documents = max_documents if max_documents and max_documents > 0 else None
        self.clock = clock
        self.started = 0
        self._began = clock()

    def start(self) -> None:
        """The run begins now (the minutes count from here)."""
        self._began = self.clock()
        self.started = 0

    def draw(self, items: Iterable[Item]) -> Iterator[Item]:
        """The items, each counted as it is drawn (started)."""
        for item in items:
            self.started += 1
            yield item

    def reached(self) -> Optional[str]:
        """`documents` or `minutes` when no further document should start, else None."""
        if self.max_documents is not None and self.started >= self.max_documents:
            return "documents"
        if self.max_minutes is not None and self.clock() - self._began >= self.max_minutes * 60:
            return "minutes"
        return None

    def outcome(self, chosen: int) -> dict[str, object]:
        """What the run did of the `chosen` documents: `done`, `remaining` and what `stopped_by` it."""
        remaining = max(0, chosen - self.started)
        why = self.reached() if remaining else None
        return {"done": self.started, "remaining": remaining, "stopped_by": why or "finished"}


__all__ = ["Limits"]
