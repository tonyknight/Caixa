"""The maintenance model (PDF-Maintenance ticket 20261205-01, R1 and R5): what OCR and a local model could
still add to the documents in a box, what it would cost, and how ready the box is for Phase 2."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.documents import records
from caixa.documents.pdf import ocr
from pdf_family import PdfFamily

OCR = ocr.tools().ready
needs_ocr = pytest.mark.skipif(not OCR, reason="OCR tools missing here")


@pytest.fixture
def scans(pdf_family: PdfFamily, tmp_path: Path) -> Path:
    folder = tmp_path / "scans"
    folder.mkdir()
    for name in ("scan_00482.pdf", "2024-11 Banco Atlântico Checking Statement.pdf"):
        shutil.copyfile(pdf_family.root / name, folder / name)
    return folder


def _runs(box: Box, stage: str) -> list[dict[str, Any]]:
    with box.master() as master:
        return [
            run
            for d in records.list_documents(master)
            for run in records.get_document(master, d["item_id"])["runs"]
            if run["stage"] == stage
        ]


@needs_ocr
def test_an_ocr_run_records_how_long_it_took_and_how_many_pages(scans: Path, tmp_path: Path) -> None:
    box = Box.create(tmp_path / "Box", name="Our box")
    PdfCollector().run(box, scans, {"workers": 1}, lambda step: None)
    runs = _runs(box, "ocr")
    assert runs and all(isinstance(r["report"]["seconds"], float) for r in runs)
    assert all(r["report"]["pages"] >= 1 for r in runs)  # (the pages OCR worked on)


@pytest.fixture
def model(pdf_family: Any) -> Iterator[Any]:
    from stand_in_documents import DocumentModel
    from stub_server import StubServer

    server = StubServer()
    server.respond = DocumentModel(pdf_family).respond
    yield server
    server.close()


def _read(box: Box, folder: Path, model: Any) -> None:
    from caixa import settings

    settings.save(box, {"documents.ocr": False, "summaries.provider": "endpoint",
                        "summaries.endpoint": model.endpoint, "summaries.model": "stand-in"})  # fmt: skip
    PdfCollector().run(box, folder, {"workers": 1}, lambda step: None)


def test_a_reading_run_records_how_long_it_took(scans: Path, tmp_path: Path, model: Any) -> None:
    box = Box.create(tmp_path / "Box", name="Our box")
    _read(box, scans, model)
    runs = _runs(box, "enrich")
    assert runs and all(isinstance(r["report"]["seconds"], float) and r["report"]["seconds"] >= 0 for r in runs)
