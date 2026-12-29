"""Two small vaults, for the tests of lists and of what a person does on the page: `made`, a fixture."""

from __future__ import annotations

from pathlib import Path

import pytest
from video_family import film

from qvideo import importer
from qvideo.vault import Vault

MUSIC = [
    "[The Paper Lanterns] [Salt] [1976]", "[The Paper Lanterns] [Salt] [1981] [Live in Porto]", "[Ana Reis] [Salt] [1979]",
    "[Ana Reis & Olle Brandt] [Água] [1979]", "[Ana Reis] [Lighthouse (feat. Rui Prado)] [1979]", "[Olle Brandt] [Only One] [1990]",
    "Loose ends",
]  # fmt: skip

HOME = ["(2004-07-04) 18-30-05 [Ana Cruz]", "(2004-07-04) 18-31-00 [Ana Cruz] The pier", "(2005-01-02) 09-00-00 [Teo Cruz]"]  # fmt: skip


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Two vaults, to be copied."""
    root = tmp_path_factory.mktemp("lists")
    for purpose, all_of_it in ("entertainment", MUSIC), ("home", HOME):
        (root / f"from {purpose}").mkdir()
        for number, name in enumerate(all_of_it):
            film(root / f"from {purpose}" / f"{name}.mp4", "avc", number + (20 if purpose == "home" else 0), 1)  # fmt: skip
        with Vault.create(root / purpose, purpose) as vault:
            importer.take_in(vault, root / f"from {purpose}")
    return {purpose: root / purpose for purpose in ("entertainment", "home")}
