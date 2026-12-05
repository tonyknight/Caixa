"""The library workbench's scan (PDF-Maintenance ticket 20261205-05, R8, D1): a folder of PDFs is classified by
name as ready for the organized import or left over with the reason, in a sidecar store, and a rescan only
looks at what changed."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any

import pytest

from caixa.box import Box

READY = "(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf"
YEAR = "(2023) Lease (Rui Pereira).pdf"
LEFT = {
    "(2022-05) Receipt (Café Central).pdf": "is (YYYY-MM)",
    "(2021-05-10) Notes.pdf": "no author",
    "Statement 2024 (Banco Atlântico).pdf": "does not start",
    "(2024-02-30) Gas (Energia do Norte).pdf": "not a real date",
}


def _pdf(path: Path, line: str = "x") -> None:
    import pymupdf

    path.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), line)
    document.save(path)
    document.close()


@pytest.fixture
def library(tmp_path: Path) -> Path:
    folder = tmp_path / "library"
    for name in (READY, YEAR, *LEFT):
        _pdf(folder / name, name)
    _pdf(folder / "taxes" / "(2020-01-02) Return (Finanças).pdf")  # (a folder inside it)
    _pdf(folder / "SCAN0001.PDF")  # (any case)
    (folder / "notes.txt").write_text("not a pdf", encoding="utf-8")
    (folder / ".hidden.pdf").write_bytes(b"%PDF-1.4")
    return folder


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "Box", name="Our box")


# --- The store (T01) --------------------------------------------------------------------------------------------


def test_the_store_is_a_sidecar_only_its_owner_can_read(box: Box) -> None:
    from caixa.library.store import Library

    with Library.open(box) as library:
        library.folder(str(box.root.parent / "somewhere"))
    path = box.work_dir("library") / "library.sqlite"
    assert path.is_file() and stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


def test_the_store_keeps_folders_and_files_and_forgets_nothing_it_was_not_told(box: Box, tmp_path: Path) -> None:
    from caixa.library.store import Library

    with Library.open(box) as library:
        folder = library.folder("/a/folder")
        assert library.folder("/a/folder") == folder  # (the same folder is the same record)
        library.put_file(folder, "/a/folder/one.pdf", "one.pdf", 10, 5, "ready", None)
        library.put_file(folder, "/a/folder/one.pdf", "one.pdf", 20, 6, "leftover", "no author")  # (updated, not added)
        files = library.files(folder)
        assert [(f["path"], f["size"], f["status"], f["reason"]) for f in files] == [("/a/folder/one.pdf", 20, "leftover", "no author")]
        assert library.counts(folder) == {"ready": 0, "leftover": 1, "reasons": {"no author": 1}}
        library.mark_gone(folder, keep=set())
        assert library.files(folder) == [] and library.counts(folder)["leftover"] == 0
