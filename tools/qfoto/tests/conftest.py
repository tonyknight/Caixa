"""Shared setup: the made-up photos."""

from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

os.environ["QFOTO_MAP_SERVER"] = "http://127.0.0.1:1"  # no test downloads real maps

from photo_family import Family, build  # noqa: E402  (needs the path above)

from qfoto.parallel import Workers  # noqa: E402


@pytest.fixture(scope="session")
def family(tmp_path_factory: pytest.TempPathFactory) -> Family:
    """The made-up photos (`photo_family.py`). Read-only: copy them before changing anything."""
    if shutil.which("exiftool") is None:
        pytest.skip("exiftool is not installed")
    return build(tmp_path_factory.mktemp("family"))


@pytest.fixture
def unhurried(monkeypatch: pytest.MonkeyPatch) -> None:
    """Workers that take their time, so that there is something left when a test says stop."""
    real = Workers.do

    def do(self: Workers, work: Any, *given: Any) -> Any:
        time.sleep(0.2)
        return real(self, work, *given)

    monkeypatch.setattr(Workers, "do", do)
