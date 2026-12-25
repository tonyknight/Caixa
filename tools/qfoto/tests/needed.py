"""The tools a test may need. (Not in `conftest.py`: beside another tool's tests, as in Caixa, that
name is another file's.)"""

from __future__ import annotations

import shutil

import pytest


def needs(tool: str) -> pytest.MarkDecorator:
    """Skip a test whose tool is not installed, and say so."""
    return pytest.mark.skipif(shutil.which(tool) is None, reason=f"{tool} is not installed")
