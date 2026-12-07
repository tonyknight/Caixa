"""What must not be in the repository (InterfaceUpdates D22): screenshots are artifacts, never files."""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic")


def test_no_screenshot_is_kept_in_the_projects_documents() -> None:
    tracked = subprocess.run(
        ["git", "ls-files", "docs/ai"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    assert [f for f in tracked if f.lower().endswith(IMAGES)] == []
