"""Long work shared out over threads, its results saved one at a time (D15).

Reading documents with a model, or embedding them, spends nearly all its time waiting for the
model, and the model (Apple Intelligence's helpers, or an endpoint) can answer several requests at
once. Saving what came back (the database, files moved, the session log) must stay on one thread.
`in_parallel` does both:

- `ask(item)` runs on up to `workers` threads at once;
- `save(item, future)` runs on the caller's thread as each finishes, in the order they finish; the
  future holds the answer, or the error `ask` raised. With `ordered`, in the order the items came
  instead, so what is saved does not depend on which answer came first (two documents that would
  take the same name get it in the same order every time). Completed futures buffer in a
  bounded queue when an earlier item is still running so other workers stay fed rather than going
  idle behind one slow answer;
- `items` is drawn lazily, on the caller's thread, only when a thread is free, so preparing an item
  (reading the database) also stays on the caller's thread and never runs far ahead;
- once `stop()` is true no new item starts; those already asked are still saved;
- an exception from `save` (a cancel, say) stops new work, cancels what has not started, and is
  raised when the running calls have ended.

With `processes`, `ask` runs in processes of its own (spawned, as the PDF import's examining is)
instead of threads: for work that is the computer's own, such as OCR, which OCRmyPDF does not
support in several threads of one process. `ask` must then be a module's function, and the items
and answers picklable. With one worker, it stays in a thread of this process.
"""

from __future__ import annotations

import multiprocessing
import os
from collections import deque
from concurrent.futures import (
    FIRST_COMPLETED,
    Executor,
    Future,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
    wait,
)
from typing import Callable, Iterable, Iterator, TypeVar

CORES = os.cpu_count() or 1
USUAL_WORKERS = max(1, CORES - 1)
"""The rule for every long job: one worker for each processor core but one, unless told otherwise."""
MOST_WORKERS = max(12, CORES)


Item = TypeVar("Item")
Answer = TypeVar("Answer")


def in_parallel(
    items: Iterable[Item],
    ask: Callable[[Item], Answer],
    save: Callable[[Item, "Future[Answer]"], None],
    workers: int,
    stop: Callable[[], bool] = lambda: False,
    processes: bool = False,
    ordered: bool = False,
) -> None:
    """Ask for every item on up to `workers` threads, saving each here (see the module text)."""
    source: Iterator[Item] = iter(items)
    running: dict["Future[Answer]", Item] = {}
    count = max(1, int(workers))
    pool: Executor = (
        ProcessPoolExecutor(max_workers=count, mp_context=multiprocessing.get_context("spawn"))
        if processes and count > 1
        else ThreadPoolExecutor(max_workers=count)
    )
    finished = False
    order: deque["Future[Answer]"] = deque()  # (with `ordered`: as submitted)
    ready: dict["Future[Answer]", Item] = {}
    max_ready = max(count * 2, 8)

    def fill() -> None:
        while len(running) < count and (not ordered or len(ready) < max_ready) and not stop():
            try:
                item = next(source)
            except StopIteration:
                return
            future = pool.submit(ask, item)
            running[future] = item
            if ordered:
                order.append(future)

    try:
        fill()
        while running:
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            if ordered:
                for future in done:
                    ready[future] = running.pop(future)
                while order and order[0] in ready:
                    future = order.popleft()
                    save(ready.pop(future), future)
            else:
                for future in done:
                    save(running.pop(future), future)
            fill()
        finished = True
    finally:
        pool.shutdown(wait=True, cancel_futures=not finished)


__all__ = ["in_parallel"]
