"""Shared setup: the made-up videos."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from video_family import Family, available, build  # noqa: E402  (needs the path above)


@pytest.fixture(scope="session")
def family(tmp_path_factory: pytest.TempPathFactory) -> Family:
    """The made-up videos (`video_family.py`). Read-only: ask for `own_family` to change anything."""
    if not available():
        pytest.skip("FFmpeg or exiftool is not installed")
    return build(tmp_path_factory.mktemp("family"))


@pytest.fixture
def own_family(family: Family, tmp_path: Path) -> Family:
    """A copy of the made-up videos, for a test that changes them."""
    shutil.copytree(family.root, tmp_path / "family")
    return Family(tmp_path / "family")
