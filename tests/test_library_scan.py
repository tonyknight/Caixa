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
MONTH = "(2022-05) Receipt (Café Central).pdf"  # (a month is a date: ticket 20261207-04)
LEFT = {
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
    for name in (READY, YEAR, MONTH, *LEFT):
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


# --- Scanning and classifying (T02) -----------------------------------------------------------------------------


def _by_name(box: Box, folder: Path) -> dict[str, dict[str, Any]]:
    from caixa.library.store import Library

    with Library.open(box) as library:
        return {f["name"]: f for f in library.files(library.folder(str(folder)), limit=1000)}


def test_every_pdf_is_classified_by_its_name(box: Box, library: Path) -> None:
    from caixa.library.scan import scan

    done = scan(box, library)
    files = _by_name(box, library)
    assert done["new"] == len(files) == 8 and done["changed"] == 0 and done["gone"] == 0
    assert files[READY]["status"] == "ready" and files[YEAR]["status"] == "ready" and files[MONTH]["status"] == "ready"
    assert files["(2020-01-02) Return (Finanças).pdf"]["status"] == "ready"  # (in a folder inside it)
    assert files["SCAN0001.PDF"]["status"] == "leftover" and "does not start" in files["SCAN0001.PDF"]["reason"]
    for name, reason in LEFT.items():
        assert files[name]["status"] == "leftover" and reason in files[name]["reason"], name
    assert not {"notes.txt", ".hidden.pdf"} & set(files)  # (not a PDF; hidden)
    assert files[READY]["size"] == (library / READY).stat().st_size and files[READY]["sha256"] is None  # (not hashed yet)


def test_a_rescan_only_looks_at_what_changed(box: Box, library: Path) -> None:
    from caixa.library.scan import scan

    scan(box, library)
    again = scan(box, library)
    assert (again["new"], again["changed"], again["gone"], again["unchanged"]) == (0, 0, 0, 8)
    (library / YEAR).write_bytes((library / YEAR).read_bytes() + b"\n%changed")  # (a file that changed)
    (library / LEFT_NAME_TO_REMOVE).unlink()  # (a file that went)
    _pdf(library / "(2019) Insurance (Seguradora Horizonte).pdf")  # (a file that came)
    third = scan(box, library)
    assert (third["new"], third["changed"], third["gone"], third["unchanged"]) == (1, 1, 1, 6)
    files = _by_name(box, library)
    assert LEFT_NAME_TO_REMOVE not in files and files["(2019) Insurance (Seguradora Horizonte).pdf"]["status"] == "ready"


LEFT_NAME_TO_REMOVE = "(2021-05-10) Notes.pdf"


def test_a_renamed_file_is_reclassified_the_new_name_being_all_that_decides(box: Box, library: Path) -> None:
    from caixa.library.scan import scan

    scan(box, library)
    (library / "Statement 2024 (Banco Atlântico).pdf").rename(library / "(2024) Statement (Banco Atlântico).pdf")
    scan(box, library)
    files = _by_name(box, library)
    assert files["(2024) Statement (Banco Atlântico).pdf"]["status"] == "ready" and "Statement 2024 (Banco Atlântico).pdf" not in files


def test_a_folder_that_is_not_one_or_is_inside_the_box_is_refused(box: Box, library: Path, tmp_path: Path) -> None:
    from caixa.library.scan import LibraryError, scan

    with pytest.raises(LibraryError):
        scan(box, tmp_path / "nowhere")
    with pytest.raises(LibraryError):
        scan(box, library / READY)  # (a file)
    inside = box.root / "Documents"
    inside.mkdir(exist_ok=True)
    with pytest.raises(LibraryError):
        scan(box, inside)
    with pytest.raises(LibraryError):
        scan(box, box.root)


def test_links_are_not_followed(box: Box, library: Path, tmp_path: Path) -> None:
    from caixa.library.scan import scan

    outside = tmp_path / "outside"
    _pdf(outside / "(2024) Private (Somebody).pdf")
    (library / "link").symlink_to(outside, target_is_directory=True)
    (library / "file-link.pdf").symlink_to(outside / "(2024) Private (Somebody).pdf")
    scan(box, library)
    assert not {"(2024) Private (Somebody).pdf", "file-link.pdf"} & set(_by_name(box, library))


# --- The service, the commands and the Jobs page (T03) ------------------------------------------------------------


def _service(box: Box, read_only: bool = False) -> Any:
    from caixa.service import Service

    service = Service(read_only=read_only)
    service.box_open(str(box.root))
    return service


def test_the_scan_is_a_job_and_the_status_says_what_it_found(box: Box, library: Path) -> None:
    service = _service(box)
    try:
        job = service.call("library.scan", {"folder": str(library)})
        done = service.wait(job["id"], 120)
        assert done["status"] == "done", done["error"]
        assert done["result"]["new"] == 8 and done["result"]["ready"] == 4 and done["result"]["leftover"] == 4
        told = service.call("library.status", {})
        assert told["folder"]["path"] == str(library.resolve()) and told["counts"]["ready"] == 4
        assert told["counts"]["reasons"] and sum(told["counts"]["reasons"].values()) == 4
        assert len(told["files"]) == 8 and {f["name"] for f in told["files"]} >= {READY, "SCAN0001.PDF"}
        only = service.call("library.status", {"status": "leftover", "reason": next(iter(told["counts"]["reasons"])), "limit": 1})
        assert len(only["files"]) == 1 and only["files"][0]["status"] == "leftover"
    finally:
        service.close()


def test_a_folder_that_cannot_be_scanned_is_refused_before_a_job_is_made(box: Box, tmp_path: Path) -> None:
    from caixa.service import ServiceError

    service = _service(box)
    try:
        for bad in (str(tmp_path / "nowhere"), str(box.root)):
            with pytest.raises(ServiceError) as refused:
                service.call("library.scan", {"folder": bad})
            assert refused.value.kind == "invalid_params"
        assert service.call("jobs.list", {}) == []
    finally:
        service.close()


def test_the_status_is_read_only_safe_and_empty_before_a_scan(box: Box, library: Path) -> None:
    quiet = _service(box, read_only=True)
    try:
        assert quiet.call("library.status", {}) == {"folders": [], "folder": None, "counts": {"ready": 0, "leftover": 0, "reasons": {}}, "files": []}
        assert not (box.work_dir("library") / "library.sqlite").exists()  # (asking made nothing)
    finally:
        quiet.close()
    service = _service(box)
    try:
        service.wait(service.call("library.scan", {"folder": str(library)})["id"], 120)
    finally:
        service.close()
    reader = _service(box, read_only=True)
    try:
        assert reader.call("library.status", {})["counts"]["ready"] == 4
    finally:
        reader.close()


def test_the_commands(box: Box, library: Path, capsys: pytest.CaptureFixture[str]) -> None:
    import json

    from caixa import cli

    root = str(box.root)
    assert cli.main(["library", "scan", str(library), "--box", root]) == 0
    said = capsys.readouterr().out
    assert "8 PDFs" in said and "4 ready" in said and "4 left over" in said
    assert cli.main(["library", "status", "--box", root]) == 0
    said = capsys.readouterr().out
    assert "does not start" in said and "no author" in said and SKIPPED_HINT in said
    assert cli.main(["library", "status", "--reason", "has no author in brackets after the date", "--box", root, "--json"]) == 0
    files = json.loads(capsys.readouterr().out)["files"]
    assert {f["name"] for f in files} == {"(2021-05-10) Notes.pdf"}


SKIPPED_HINT = "(2021-05-10) Notes.pdf"
