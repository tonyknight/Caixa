"""Time-boxed jobs (PDF-Maintenance ticket 20261205-02, R2): OCR and reading take `max_minutes` and
`max_documents`, stop cleanly between documents, say what is left, and the next run takes it."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.documents import records
from caixa.documents.pdf import ocr
from pdf_family import PdfFamily

needs_ocr = pytest.mark.skipif(not ocr.tools().ready, reason="OCR tools missing here")


# --- Limits (T01) -------------------------------------------------------------------------------------------


def test_documents_are_counted_as_they_start_and_the_limit_is_exact() -> None:
    from caixa.documents.limits import Limits

    limits = Limits(max_documents=2)
    limits.start()
    drawn = []
    for item in limits.draw(iter("abcde")):  # (what `in_parallel` does: ask `reached` before each draw)
        drawn.append(item)
        if limits.reached():
            break
    assert drawn == ["a", "b"] and limits.reached() == "documents" and limits.started == 2


def test_minutes_pass_on_the_clock_given() -> None:
    from caixa.documents.limits import Limits

    now = [1000.0]
    limits = Limits(max_minutes=2, clock=lambda: now[0])
    limits.start()
    assert limits.reached() is None
    now[0] += 119
    assert limits.reached() is None
    now[0] += 2
    assert limits.reached() == "minutes"


def test_no_limit_never_stops_and_a_run_says_how_it_ended() -> None:
    from caixa.documents.limits import Limits

    limits = Limits()
    limits.start()
    assert list(limits.draw(iter(range(1000)))) == list(range(1000)) and limits.reached() is None
    assert limits.outcome(chosen=1000) == {"done": 1000, "remaining": 0, "stopped_by": "finished"}
    capped = Limits(max_documents=3)
    capped.start()
    list(capped.draw(iter(range(3))))
    assert capped.outcome(chosen=10) == {"done": 3, "remaining": 7, "stopped_by": "documents"}


# --- OCR and reading stop between documents (T02) -----------------------------------------------------------


@pytest.fixture
def waiting(pdf_family: PdfFamily, tmp_path: Path) -> Box:
    """Two scans waiting for OCR, and a statement, imported with OCR and the model off."""
    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"documents.ocr": False, "documents.enrich": False, "workers": 1})
    folder = tmp_path / "pdfs"
    folder.mkdir()
    for name in ("scan_00482.pdf", "download.pdf", "2024-11 Banco Atlântico Checking Statement.pdf"):
        shutil.copyfile(pdf_family.root / name, folder / name)
    PdfCollector().run(box, folder, {"workers": 1}, lambda step: None)
    return box


def _statuses(box: Box, column: str) -> list[str]:
    with box.master() as master:
        return [str(r[0]) for r in master.connection.execute(f"SELECT {column} FROM documents ORDER BY original_filename")]


@needs_ocr
def test_ocr_stops_after_the_documents_asked_for_and_the_next_run_takes_the_rest(waiting: Box) -> None:
    from caixa.documents.limits import Limits
    from caixa.documents.reprocess import reprocess

    first = reprocess(waiting, failed_only=True, limits=Limits(max_documents=1))
    assert (first["done"], first["remaining"], first["stopped_by"]) == (1, 1, "documents")
    assert _statuses(waiting, "ocr_status").count("needs_ocr") == 1  # (one is left waiting)
    second = reprocess(waiting, failed_only=True)
    assert (second["done"], second["remaining"], second["stopped_by"]) == (1, 0, "finished")
    assert "needs_ocr" not in _statuses(waiting, "ocr_status")


@needs_ocr
def test_ocr_stops_when_the_minutes_have_passed_after_the_document_in_progress(waiting: Box) -> None:
    from caixa.documents.limits import Limits
    from caixa.documents.reprocess import reprocess

    now = [0.0]

    def clock() -> float:
        now[0] += 40  # (each look at the clock is 40 seconds later)
        return now[0]

    first = reprocess(waiting, failed_only=True, limits=Limits(max_minutes=1, clock=clock))
    assert first["stopped_by"] == "minutes" and first["done"] == 1 and first["remaining"] == 1
    assert _statuses(waiting, "ocr_status").count("needs_ocr") == 1  # (the one in progress was finished)


@pytest.fixture
def model(pdf_family: Any) -> Iterator[Any]:
    from stand_in_documents import DocumentModel
    from stub_server import StubServer

    server = StubServer()
    server.respond = DocumentModel(pdf_family).respond
    yield server
    server.close()


def test_reading_stops_after_the_documents_asked_for_and_the_next_run_takes_the_rest(waiting: Box, model: Any) -> None:
    from caixa.documents.enrich import enrich_documents
    from caixa.documents.limits import Limits

    settings.save(waiting, {"documents.enrich": True, "summaries.provider": "endpoint",
                            "summaries.endpoint": model.endpoint, "summaries.model": "stand-in"})  # fmt: skip
    first = enrich_documents(waiting, limits=Limits(max_documents=1))
    assert (first["done"], first["remaining"], first["stopped_by"]) == (1, 2, "documents")
    assert _statuses(waiting, "ai_status").count("pending") == 2
    second = enrich_documents(waiting)
    assert (second["done"], second["remaining"], second["stopped_by"]) == (2, 0, "finished")
    assert "pending" not in _statuses(waiting, "ai_status")
