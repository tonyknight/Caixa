"""What takes long and nobody has to wait for: it is done after videos came in, and comes onto the page every now and then."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Iterator, Sequence, TypeVar

from qvideo import index
from qvideo.parallel import Workers
from qvideo.reading import Cancelled, Progress
from qvideo.vault import Vault

Wanted = TypeVar("Wanted")
Done = TypeVar("Done")

OFTEN, SELDOM = 30.0, 600.0  # seconds until the page has what was done: more and more of them


@dataclass
class Report:
    done: int = 0
    failed: int = 0  # of those
    stopped: bool = False


def go_through(
    vault: Vault,
    wanted: Sequence[Wanted],
    work: Callable[[Workers, Wanted], Done],
    write: Callable[[Wanted, Done], int],
    *,
    what: str,
    workers: int | None = None,
    progress: Progress | None = None,
    cancelled: Cancelled,
) -> Report:
    """Do `work` on each, on the workers; `write` what came of it into the database, and give the video's number. Stopped, the rest
    waits for the next time."""
    report = Report()
    if not wanted:
        return report
    with Workers(workers) as pool:
        # (each takes as long as looking into many: they have processes as soon as there are some)
        pool.expect(len(wanted) * 10)

        def ask(one: Wanted) -> tuple[Wanted, Done]:
            return one, work(pool, one)

        coming: Iterator[tuple[Wanted, Done]] = pool.in_order(ask, wanted, cancelled)
        more, wait = True, OFTEN
        while more:
            with index.keeping(vault) as changes:
                until, more = time.monotonic() + wait, False
                for one, done in coming:
                    with vault.database:
                        changes.videos.add(write(one, done))
                    report.done += 1
                    if progress is not None:
                        progress(what, len(wanted), report.done, "")
                    if time.monotonic() > until:
                        more = True
                        break
            wait = min(wait * 2, SELDOM)
    report.stopped = report.done < len(wanted)
    return report
