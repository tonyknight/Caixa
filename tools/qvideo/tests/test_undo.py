"""Taking back an import: its files go into a folder, and nothing else is touched."""

from __future__ import annotations

from pathlib import Path

import pytest
from inside_vaults import contents, rows
from video_family import Family

from qvideo import arrivals, importer, undo
from qvideo.errors import QvideoError
from qvideo.vault import Vault


def test_one_of_two_imports(tmp_path: Path, own_family: Family) -> None:
    home = own_family.home
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, home / "2004")
        held, files = rows(vault), contents(vault.root)
        importer.take_in(vault, home, move=True)
        first, second = undo.imports(vault)
        assert (first.videos, second.how) == (4, "move")
        brought = contents(vault.root).keys() - files.keys()

        with pytest.raises(QvideoError, match="is in the vault"):
            undo.take_back(vault, second.number, vault.root / "out")
        with pytest.raises(QvideoError, match="Nothing is here"):
            undo.take_back(vault, "another", tmp_path / "out")

        report = undo.take_back(vault, second.number, tmp_path / "out")
        assert not report.missing and not report.failed and len(report.taken) == second.videos
        assert contents(vault.root) == files and rows(vault) == held
        assert contents(tmp_path / "out").keys() == brought and "2011/boat.xmp" in brought
        assert not (vault.root / "2011").exists()
        assert set(arrivals.read(vault.folder).imports) == {first.number}
        assert len(arrivals.read(vault.folder).films) == 4

        # and the same can come in again
        again = importer.take_in(vault, tmp_path / "out")
        assert len(again.of("transferred")) == second.videos
