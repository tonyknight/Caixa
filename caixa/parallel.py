"""Long work shared out over threads, its results saved one at a time (D15).

Reading documents with a model, or embedding them, spends nearly all its time waiting for the
model, and the model (Apple Intelligence's helpers, or an endpoint) can answer several requests at
once. Saving what came back (the database, files moved, the session log) must stay on one thread.
`in_parallel` does both:

- `ask(item)` runs on up to `workers` threads at once;
- `save(item, future)` runs on the caller's thread as each finishes, in the order they finish; the
  future holds the answer, or the error `ask` raised;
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
from concurrent.futures import (
    FIRST_COMPLETED,
    Executor,
    Future,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
    wait,
)
from typing import Callable, Iterable, Iterator, TypeVar

Item = TypeVar("Item")
Answer = TypeVar("Answer")


def in_parallel(
    items: Iterable[Item],
    ask: Callable[[Item], Answer],
    save: Callable[[Item, "Future[Answer]"], None],
    workers: int,
    stop: Callable[[], bool] = lambda: False,
    processes: bool = False,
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

    def fill() -> None:
        while len(running) < count and not stop():
            try:
                item = next(source)
            except StopIteration:
                return
            running[pool.submit(ask, item)] = item

    try:
        fill()
        while running:
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for future in done:
                save(running.pop(future), future)
            fill()
        finished = True
    finally:
        pool.shutdown(wait=True, cancel_futures=not finished)


__all__ = ["in_parallel"]
