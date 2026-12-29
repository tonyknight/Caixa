"""The made-up sources of qvideo's tests (`tools/qvideo/tests/made_up_sources.py`), beside those of qaudio, which have the
same name; both can be made to wait."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

FILE = Path(__file__).resolve().parents[2] / "tools" / "qvideo" / "tests" / "made_up_sources.py"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("made_up_sources_of_videos", FILE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


made_up = _load()
