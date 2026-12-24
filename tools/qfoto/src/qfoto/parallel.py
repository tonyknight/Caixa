"""Many workers, each with an exiftool of its own."""

from __future__ import annotations

import json
import os
import pickle
import subprocess
import sys
import threading
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from types import TracebackType
from typing import Any, Callable, Iterable, Iterator, TypeVar

from qfoto import helper
from qfoto.errors import QfotoError
from qfoto.exiftool import Exiftool

Item = TypeVar("Item")
Done = TypeVar("Done")

FEW = 50  # items: for no more than these, processes take longer to start than they save
AHEAD = 8  # pieces of work begun for each worker, so that a slow one leaves the others enough to do

# How a worker's process starts: with the same places to import from, and none of the folder it is in.
START = "import json, sys; sys.path[:] = json.loads(sys.argv[1]); from qfoto import helper; helper.main()"


def usual() -> int:
    """How many workers to use when nobody says: one for each core but one. The sooner a long job is
    done, the sooner the computer is free again; and one core is left to use it with meanwhile."""
    return max(1, (os.cpu_count() or 1) - 1)


class Gone(QfotoError):
    """A worker's process ended in the middle of its work."""


class _Process:
    """A worker's own process (`helper.py`), and the asking of it."""

    def __init__(self) -> None:
        if not Path(sys.executable or "").name.lower().startswith(("python", "pypy")):
            raise OSError("this is a program with Python inside: it cannot be started as Python")
        places = json.dumps([os.path.abspath(one) for one in sys.path])
        self._process = subprocess.Popen(
            [sys.executable, "-I", f"-Xutf8={sys.flags.utf8_mode}", "-c", START, places],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            start_new_session=True,  # so that Ctrl-C does not reach it
        )
        assert self._process.stdin is not None and self._process.stdout is not None
        self._ask, self._answers = self._process.stdin, self._process.stdout
        try:
            if pickle.load(self._answers) != helper.READY:
                raise OSError("a worker's process did not start")
        except (EOFError, pickle.UnpicklingError) as error:
            self.close()
            raise OSError("a worker's process did not start") from error

    def do(self, work: Callable[..., Any], given: tuple[Any, ...]) -> Any:
        try:
            self._ask.write(pickle.dumps((work, given)))
            self._ask.flush()
            well, answer = pickle.load(self._answers)
        except (OSError, EOFError, pickle.UnpicklingError) as error:
            raise Gone("a worker's process ended in the middle of its work") from error
        if not well:
            raise answer
        return answer

    def close(self) -> None:
        try:
            self._ask.close()
        except OSError:
            pass  # (it is gone already)
        try:
            self._process.wait(10)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
        self._answers.close()


class Workers:
    """Threads, for work that waits for the disk. In a long job each has a process of its own as well,
    for work that computes (`do`): Python does one thing at a time in a process, however many threads
    it has."""

    def __init__(self, count: int | None = None) -> None:
        self.count = max(1, count or usual())
        self._pool = ThreadPoolExecutor(self.count, thread_name_prefix="qfoto")
        self._own = threading.local()
        self._tools: list[Exiftool | _Process] = []
        self._guard = threading.Lock()
        self._apart = False

    def expect(self, items: int) -> None:
        """Say how many items there are to do: whether processes are worth starting."""
        self._apart = items > FEW

    def do(self, work: Callable[..., Done], *given: Any) -> Done:
        """Do `work(*given, exiftool)` with what the worker that asks has: its process, in a long job.
        So `work` must be a function of a module, and what it is given and gives must be plain."""
        if self._apart:
            process: _Process | None = getattr(self._own, "process", None)
            if process is None:
                try:
                    process = self._own.process = self._keep(_Process())
                except OSError:
                    self._apart = False  # then it is done here, more slowly
            if process is not None:
                try:
                    done: Done = process.do(work, given)
                    return done
                except Gone:
                    self._own.process = None  # another is started for the next
                    raise
        tool: Exiftool | None = getattr(self._own, "exiftool", None)
        if tool is None:
            tool = self._own.exiftool = self._keep(Exiftool())
        return work(*given, tool)

    def _keep(self, tool: Any) -> Any:
        with self._guard:
            self._tools.append(tool)
        return tool

    def in_order(
        self,
        work: Callable[[Item], Done],
        items: Iterable[Item],
        cancelled: Callable[[], bool] = lambda: False,
    ) -> Iterator[Done]:
        """Do `work` on every item, several at a time, and give the results in the items' order. Only
        some are ahead at any moment, so that results do not pile up. Once `cancelled`, which is asked
        after each result, nothing more is begun; what was begun is finished and given."""
        ahead: deque[Future[Done]] = deque()
        waiting, stopping = iter(items), False
        try:
            while True:
                if stopping:
                    for one in ahead:
                        one.cancel()
                else:
                    while len(ahead) < AHEAD * self.count:
                        try:
                            ahead.append(self._pool.submit(work, next(waiting)))
                        except StopIteration:
                            break
                if not ahead or ahead[0].cancelled():
                    return
                yield ahead.popleft().result()
                stopping = stopping or cancelled()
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
