"""Work shared out over threads, saved one at a time (InterfaceUpdates hot fix 20261130-22, D15)."""

from __future__ import annotations

import threading
import time
from concurrent.futures import Future
from typing import Any

import pytest

from caixa.parallel import in_parallel


class Counter:
    def __init__(self) -> None:
        self.now = 0
        self.most = 0
        self.lock = threading.Lock()

    def ask(self, item: int) -> int:
        with self.lock:
            self.now += 1
            self.most = max(self.most, self.now)
        time.sleep(0.05)
        with self.lock:
            self.now -= 1
        return item * 10


def test_up_to_the_workers_run_at_once_and_saves_stay_on_this_thread() -> None:
    counter, saved, threads = Counter(), [], set()

    def save(item: int, future: "Future[int]") -> None:
        threads.add(threading.get_ident())
        saved.append((item, future.result()))

    in_parallel(range(12), counter.ask, save, workers=4)
    assert 1 < counter.most <= 4
    assert sorted(saved) == [(i, i * 10) for i in range(12)]
    assert threads == {threading.get_ident()}


def test_items_are_drawn_only_as_a_thread_comes_free() -> None:
    drawn: list[int] = []

    def items() -> Any:
        for item in range(10):
            drawn.append(item)
            yield item

    def save(item: int, future: "Future[int]") -> None:
        assert len(drawn) <= item + 3  # never more than the workers ahead of what is saved

    in_parallel(items(), Counter().ask, save, workers=2)
    assert drawn == list(range(10))


def test_stop_ends_new_work_and_saves_what_started() -> None:
    saved: list[int] = []
    in_parallel(range(20), Counter().ask, lambda item, f: saved.append(item), workers=3,
                stop=lambda: len(saved) >= 2)  # fmt: skip
    assert 2 <= len(saved) <= 5  # what was running when it stopped is still saved


def test_an_error_while_saving_is_raised_and_nothing_new_starts() -> None:
    asked: list[int] = []

    def ask(item: int) -> int:
        asked.append(item)
        time.sleep(0.02)
        return item

    def save(item: int, future: "Future[int]") -> None:
        raise KeyboardInterrupt("cancelled")

    with pytest.raises(KeyboardInterrupt):
        in_parallel(range(50), ask, save, workers=2)
    assert len(asked) <= 4


def test_an_error_while_asking_reaches_save() -> None:
    def ask(item: int) -> int:
        raise ValueError(f"no answer for {item}")

    errors: list[str] = []

    def save(item: int, future: "Future[int]") -> None:
        errors.append(str(future.exception()))

    in_parallel([1, 2], ask, save, workers=2)
    assert sorted(errors) == ["no answer for 1", "no answer for 2"]


def _timed(item: int) -> tuple[int, float, float]:
    import os

    began = time.monotonic()
    time.sleep(0.6)
    return os.getpid(), began, time.monotonic()


def test_work_can_run_in_processes() -> None:
    import os

    found: list[tuple[int, float, float]] = []
    in_parallel([1, 2], _timed, lambda item, f: found.append(f.result()), workers=2,
                processes=True)  # fmt: skip
    (one, a0, a1), (two, b0, b1) = found
    assert len({one, two, os.getpid()}) == 3  # two processes of their own
    assert a0 < b1 and b0 < a1  # at the same time


def test_ordered_saves_in_the_order_the_items_came() -> None:
    import random
    import time

    saved: list[int] = []

    def ask(n: int) -> int:
        time.sleep(random.random() / 200)  # answers arrive in any order
        return n

    in_parallel(range(40), ask, lambda n, future: saved.append(future.result()), 6, ordered=True)
    assert saved == list(range(40))
