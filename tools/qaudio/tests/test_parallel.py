"""Many workers at once."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from qaudio import parallel, sound
from qaudio.parallel import Gone, Workers


@pytest.mark.parametrize("cores, workers", [(1, 1), (2, 1), (4, 3), (16, 15), (None, 1)])
def test_every_core_but_one(
    monkeypatch: pytest.MonkeyPatch, cores: int | None, workers: int
) -> None:
    monkeypatch.setattr(os, "cpu_count", lambda: cores)
    with Workers() as pool, Workers(3) as three:
        assert (pool.count, three.count) == (workers, 3)


def test_long_jobs_are_done_in_processes_of_their_own(tmp_path: Path) -> None:
    with Workers(3) as workers:
        workers.expect(parallel.FEW + 1)
        got = list(workers.in_order(lambda n: (n, workers.do(os.getpid)), range(60)))
    assert [n for n, _pid in got] == list(range(60))
    assert os.getpid() not in {pid for _n, pid in got} and len({pid for _n, pid in got}) <= 3
    with Workers(3) as workers:
        workers.expect(3)
        assert workers.do(os.getpid) == os.getpid()


def test_errors_come_back(tmp_path: Path) -> None:
    with Workers(1) as workers:
        workers.expect(1000)
        with pytest.raises(FileNotFoundError):
            workers.do(sound.look, tmp_path / "gone.mp3")
        with pytest.raises(Gone):
            workers.do(os._exit, 3)
        assert workers.do(os.path.basename, "/a/b") == "b"


def test_stopping_begins_nothing_more() -> None:
    begun: list[int] = []
    with Workers(2) as workers:
        got = list(
            workers.in_order(lambda n: begun.append(n) or n, range(1000), lambda: len(begun) > 5)
        )
    assert got == sorted(begun)[: len(got)] and len(begun) < 100
