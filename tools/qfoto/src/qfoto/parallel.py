"""Many workers, each with an exiftool of its own."""

from __future__ import annotations

import os
import threading
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from types import TracebackType
from typing import Callable, Iterable, Iterator, TypeVar

from qfoto.exiftool import Exiftool

Item = TypeVar("Item")
Done = TypeVar("Done")


def usual() -> int:
    """How many workers to use when nobody says: one for each core but one. The sooner a long job is
    done, the sooner the computer is free again; and one core is left to use it with meanwhile."""
    return max(1, (os.cpu_count() or 1) - 1)


class Workers:
    """Threads: what they do (exiftool, reading files, drawing) does not hold Python up."""

    def __init__(self, count: int | None = None) -> None:
        self.count = max(1, count or usual())
        self._pool = ThreadPoolExecutor(self.count, thread_name_prefix="qfoto")
        self._own = threading.local()
        self._tools: list[Exiftool] = []
        self._guard = threading.Lock()

    @property
    def exiftool(self) -> Exiftool:
        """The exiftool of the worker that asks, started the first time."""
        tool: Exiftool | None = getattr(self._own, "exiftool", None)
        if tool is None:
            tool = self._own.exiftool = Exiftool()
            with self._guard:
                self._tools.append(tool)
        return tool

    def in_order(self, work: Callable[[Item], Done], items: Iterable[Item]) -> Iterator[Done]:
        """Do `work` on every item, several at a time, and give the results in the items' order. Only
        a few are ahead at any moment, so that results do not pile up."""
        ahead: deque[Future[Done]] = deque()
        waiting = iter(items)
        try:
            while True:
                while len(ahead) < 2 * self.count:
                    try:
                        ahead.append(self._pool.submit(work, next(waiting)))
                    except StopIteration:
                        break
                if not ahead:
                    return
                yield ahead.popleft().result()
        finally:
            for one in ahead:
                one.cancel()
            for one in ahead:
                if not one.cancelled():
                    one.exception()  # wait for it, so that nothing is still at work afterwards

    def close(self) -> None:
        self._pool.shutdown(wait=True, cancel_futures=True)
        for tool in self._tools:
            tool.close()

    def __enter__(self) -> Workers:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()
