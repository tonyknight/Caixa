"""How long it takes to take in 10,000 notes (Istanbul/Obsidian, R14). Run when asked for: `-m slow`."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from note_vaults import large

from caixa.box import Box
from caixa.collectors.obsidian import Obsidian
from caixa.obsidian.reader import Shown, Vault, write_vault
from caixa.obsidian.taking import take_all
from caixa.obsidian.vault import scan

pytestmark = pytest.mark.slow


def test_reading_and_drawing(tmp_path: Path) -> None:
    vault = large(tmp_path / "Vault")
    began = time.perf_counter()
    took = take_all(vault, scan(vault).notes)
    read = time.perf_counter()
    write_vault(tmp_path / "Obsidian", Vault("v1", "Vault", {}), [Shown(one.note, one.html) for one in took.notes])
    done = time.perf_counter()
    print(f"\nread and drawn {read - began:.1f} s, written {done - read:.1f} s")
    assert len(took.notes) == 10_000 and done - began < 20


def test_import_from_a_folder(tmp_path: Path) -> None:
    vault, box = large(tmp_path / "Vault"), Box.create(tmp_path / "box", "x")
    took = {}
    for what, notes in (("first", 10_000), ("again", 0)):
        began = time.perf_counter()
        assert Obsidian().run(box, vault, {}, lambda _step: None).inserted == notes
        took[what] = time.perf_counter() - began
    began = time.perf_counter()
    assert Obsidian().preview(vault, {}, box).items == 10_000
    took["preview"] = time.perf_counter() - began
    print("\n" + ", ".join(f"{what} {seconds:.1f} s" for what, seconds in took.items()))
    assert took["first"] < 60
