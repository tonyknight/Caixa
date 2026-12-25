"""The gallery's speed with 200,000 photos (R4). Slow: run with `pytest -m slow`."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from big_library import build

HERE = Path(__file__).resolve().parent


@pytest.mark.slow
def test_the_gallery_is_as_quick_as_it_should_be(tmp_path: Path) -> None:
    given = os.environ.get("QFOTO_BIG_LIBRARY")  # one made earlier, to save making another
    root = Path(given) if given else tmp_path / "library"
    if not given:
        build(root)
    ran = subprocess.run(
        ["node", str(HERE / "speed/measure.mjs"), str(root)],
        capture_output=True,
        text=True,
        env={**os.environ, "QFOTO_PYTHON": sys.executable},
    )
    print(ran.stdout)
    assert ran.returncode == 0, ran.stdout + ran.stderr
