"""Shared setup: the made-up photos, and the tools a test may need."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from photo_family import Family, build  # noqa: E402  (needs the path above)


def needs(tool: str) -> pytest.MarkDecorator:
    """Skip a test whose tool is not installed, and say so."""
    return pytest.mark.skipif(shutil.which(tool) is None, reason=f"{tool} is not installed")


@pytest.fixture(scope="session")
def family(tmp_path_factory: pytest.TempPathFactory) -> Family:
    """The made-up photos (`photo_family.py`). Read-only: copy them before changing anything."""
    if shutil.which("exiftool") is None:
        pytest.skip("exiftool is not installed")
    return build(tmp_path_factory.mktemp("family"))
