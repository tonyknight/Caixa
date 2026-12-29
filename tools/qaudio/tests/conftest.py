"""Shared setup: the made-up sounds."""

from __future__ import annotations

import shutil
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from qaudio import running
from qaudio.lookup import asking

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from audio_family import (
    F,
    Family,
    X,
    available,
    build,
    by_id3,
)  # noqa: E402  (needs the path above)


@pytest.fixture(autouse=True)
def nobody_is_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test asks the real sources: for all but those that have made-up ones, they are gone."""
    here = {
        name: replace(one, address="http://127.0.0.1:9/", pace=0)
        for name, one in asking.SOURCES.items()
    }
    monkeypatch.setattr(asking, "SOURCES", here)
    monkeypatch.setattr(asking, "WAIT", 0.0)


@pytest.fixture(autouse=True)
def nobody_is_stopped(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    """No test sees, or stops, a qaudio that serves on this computer."""
    monkeypatch.setattr(running, "NOTES", tmp_path_factory.mktemp("running"))


@pytest.fixture(scope="session")
def family(tmp_path_factory: pytest.TempPathFactory) -> Family:
    """The made-up sounds (`audio_family.py`). Read-only: ask for `own_family` to change anything."""
    if not available():
        pytest.skip("FFmpeg is not installed")
    return build(tmp_path_factory.mktemp("family"))


@pytest.fixture
def own_family(family: Family, tmp_path: Path) -> Family:
    """A copy of the made-up sounds, for a test that changes them."""
    shutil.copytree(family.root, tmp_path / "family")
    return Family(tmp_path / "family")


@pytest.fixture
def song(family: Family):  # type: ignore[no-untyped-def]
    """Write a song: `song(path, "a", TIT2="Salt")`. The same letter is the same sound."""
    base = (family.music / "Loose" / "recording 14.mp3").read_bytes()

    def make(path: Path, sound: str, **said: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base[:-40] + sound.encode().ljust(40, b"."))
        by_id3(
            *(
                X(name[2:], value) if name.startswith("x_") else F(name, value)
                for name, value in said.items()
            )
        )(path)
        return path

    return make
