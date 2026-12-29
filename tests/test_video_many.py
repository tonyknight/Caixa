"""What videos add to a box, with 50,000 in each of two vaults (Istanbul/QVideo, R19):

    python -m pytest -q -s -m slow tests/test_video_many.py

The box can be kept, to look at in a browser: `CAIXA_KEEP=<an empty folder>`. `Before.html` beside it is its index without them.
"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from caixa import video
from caixa.dashboard import overview
from caixa.service import Service
from caixa.video import find

VIDEOS = 50_000
MADE = Path(__file__).resolve().parents[1] / "tools" / "qvideo" / "tests" / "large_vault.py"


def _vault(home: Path, purpose: str) -> Path:
    """One of the vaults, made in a folder of its own. (qaudio's tests have a module of this name, too.)"""
    spec = importlib.util.spec_from_file_location("large_vault_of_videos", MADE)
    assert spec and spec.loader
    made = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(made)
    return Path(made.build(home / purpose, purpose, VIDEOS))


@pytest.mark.slow
def test_a_hundred_thousand_videos_in_two_vaults(tmp_path: Path, fixture_family: Any) -> None:
    home = Path(os.environ.get("CAIXA_KEEP") or tmp_path)
    service = Service(roots=[home])
    took: dict[str, float] = {}

    def timed(what: str, work: object) -> None:
        started = time.monotonic()
        work()  # type: ignore[operator]
        took[what] = round(time.monotonic() - started, 1)
        print(f"{what}: {took[what]} s")

    def quiet(step: object) -> None:
        pass

    try:
        service.box_create(str(home / "Box"), name="Our box", owner="Maria Costa")
        box = service._require_box()
        chat = fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
        shutil.copytree(chat.parent, home / "chat")
        done = service.wait(
            service.import_start("whatsapp", str(home / "chat" / chat.name), {})["id"], 120
        )
        assert done["status"] == "done", done["error"]
        index = home / "Box" / "index.html"
        shutil.copy2(index, home / "Before.html")
        before = index.stat().st_size
        (box.root / video.FOLDER).mkdir()
        with ProcessPoolExecutor(2) as pool:
            for vault in pool.map(_vault, (home, home), ("music", "home")):
                vault.rename(box.root / video.FOLDER / vault.name)
        timed("The way back and the page above", lambda: video.settle(box, video.vaults(box)))
        timed("The first drawing", lambda: service._index_follows_vaults(box, quiet, people=True))
        timed("Drawing again", lambda: service._index_follows_vaults(box, quiet, people=True))
        timed("What the videos say", lambda: overview(box))
        timed("What the find box is told", lambda: find.rows(box))
        page = index.read_text(encoding="utf-8")
        assert re.search(r"100,000 videos in 2 vaults", page)
        # The page itself stays as small as with one video: what the find box knows is beside it, and is asked for when
        # someone types, one letter's at a time.
        print(f"The index: {before / 1e3:.0f} kB before, {len(page) / 1e3:.0f} kB with them")
        assert len(page) < 250_000 and "&amp;video=" not in page
        assert took["The first drawing"] < 60 and took["Drawing again"] < 60
        assert took["What the videos say"] < 5 and took["The way back and the page above"] < 20
    finally:
        service.close()
