"""How many workers there are."""

from __future__ import annotations

import os

import pytest

from qfoto.parallel import Workers


@pytest.mark.parametrize("cores, workers", [(1, 1), (2, 1), (4, 3), (8, 7), (16, 15), (32, 31)])
def test_every_core_but_one(monkeypatch: pytest.MonkeyPatch, cores: int, workers: int) -> None:
    monkeypatch.setattr(os, "cpu_count", lambda: cores)
    with Workers() as pool:
        assert pool.count == workers


def test_unless_told_otherwise_or_the_computer_does_not_say(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "cpu_count", lambda: None)
    with Workers() as pool, Workers(3) as three:
        assert (pool.count, three.count) == (1, 3)
