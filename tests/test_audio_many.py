"""What audio adds to a box, with 100,000 songs in five vaults (Phase1-QaudioIntegration, R10):

    python -m pytest -q -s -m slow tests/test_audio_many.py

The box can be kept, to look at in a browser: `CAIXA_KEEP=<an empty folder>`.
"""

from __future__ import annotations

import os
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from caixa import audio
from caixa.audio import find
from caixa.dashboard import overview
from caixa.service import Service

import large_vault  # noqa: E402

VAULTS, SONGS, ARTISTS = 5, 20_000, 1_000


def _vault(home: Path, box: Path, number: int) -> Path:
    from qaudio import index
    from qaudio.vault import Vault

    tones = []
    for tone in range(
        8
    ):  # (under every name: a file may have only so many links, so each vault has its own)
        tones.append(home / "tones" / f"{number} {tone}.mp3")
        large_vault.sound(tones[-1], "mp3", 220 + 20 * tone, 1)
    with Vault.create(box / audio.FOLDER / f"Music {number}", look_up=False) as vault:
        covers = large_vault._covers(vault.covers, 12)
        large_vault.fill(vault, random.Random(number), tones, covers, SONGS, ARTISTS, 1.0)
        index.write(vault)
    return vault.root


@pytest.mark.slow
def test_a_hundred_thousand_songs_in_five_vaults(tmp_path: Path) -> None:
    home = Path(os.environ.get("CAIXA_KEEP") or tmp_path)
    service = Service(roots=[home])
    took: dict[str, float] = {}

    def timed(what: str, work: object) -> None:
        started = time.monotonic()
        work()  # type: ignore[operator]
        took[what] = round(time.monotonic() - started, 1)
        print(f"{what}: {took[what]} s")

    try:
        service.box_create(str(home / "Box"), name="Our box", owner="Maria Costa")
        box = service._require_box()
        with ThreadPoolExecutor(4) as pool:
            for vault in pool.map(lambda n: _vault(home, box.root, n), range(1, VAULTS + 1)):
                assert audio.is_vault(vault)
        timed("The way back and the page above", lambda: audio.settle(box, audio.vaults(box)))
        timed("The first drawing", lambda: service._index_follows_audio(box, lambda step: None))
        timed("Drawing again", lambda: service._index_follows_audio(box, lambda step: None))
        timed("What the audio says", lambda: overview(box))
        timed("What the find box is told", lambda: find.rows(box))
        index = (home / "Box" / "index.html").read_text(encoding="utf-8")
        assert index.count('class="ov-box ov-source"') == 1  # (one card for all of them)
        assert f"{VAULTS * SONGS:,} songs in {VAULTS} vaults" in index
        # The page itself is as small as with one song: what the find box knows is beside it, and is asked for when
        # someone types, one letter's at a time.
        assert len(index) < 200_000 and "Audio/index.html#vault=Music%201&amp;album" not in index
        print(f"The index: {len(index) / 1e3:.0f} kB")
        assert took["The first drawing"] < 30 and took["Drawing again"] < 30
        assert took["What the audio says"] < 5 and took["The way back and the page above"] < 20
    finally:
        service.close()
