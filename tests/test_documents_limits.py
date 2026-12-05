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


# --- The job options, the filter and the commands (T03) -----------------------------------------------------


@pytest.fixture
def service(waiting: Box) -> Iterator[Any]:
    from caixa.service import Service

    made = Service()
    made.box_open(str(waiting.root))
    yield made
    made.close()


def _wait(service: Any, job: dict[str, Any]) -> dict[str, Any]:
    done = service.wait(job["id"], 180)
    assert done["status"] == "done", done["error"]
    return dict(done["result"])


@needs_ocr
def test_the_ocr_job_takes_limits_and_says_what_is_left(service: Any) -> None:
    result = _wait(service, service.call("documents.reprocess", {"failed": True, "max_documents": 1}))
    assert (result["done"], result["remaining"], result["stopped_by"]) == (1, 1, "documents")
    result = _wait(service, service.call("documents.reprocess", {"failed": True}))
    assert (result["done"], result["remaining"], result["stopped_by"]) == (1, 0, "finished")


@needs_ocr
def test_a_filter_narrows_the_ocr_job_to_the_candidates_it_names(service: Any, waiting: Box) -> None:
    with waiting.master() as master:  # (one of the two scans gets a tag)
        item = next(d["item_id"] for d in records.list_documents(master) if d["original_filename"] == "download.pdf")
        records.set_tags(master, item, ["tickets"], "user_verified")
        master.commit()
    result = _wait(service, service.call("documents.reprocess", {"filter": {"tag": "tickets"}}))
    assert result["done"] == 1 and result["remaining"] == 0
    assert _statuses(waiting, "ocr_status").count("needs_ocr") == 1  # (the other scan was not touched)
    nobody = _wait(service, service.call("documents.reprocess", {"filter": {"identity": "Nobody At All"}}))
    assert nobody["done"] == 0


def test_the_reading_job_takes_limits_and_a_filter(service: Any, waiting: Box, model: Any) -> None:
    settings.save(waiting, {"documents.enrich": True, "summaries.provider": "endpoint",
                            "summaries.endpoint": model.endpoint, "summaries.model": "stand-in"})  # fmt: skip
    result = _wait(service, service.call("documents.enrich", {"max_documents": 1}))
    assert (result["done"], result["remaining"], result["stopped_by"]) == (1, 2, "documents")
    with waiting.master() as master:
        item = next(d["item_id"] for d in records.list_documents(master) if d["ai_status"] == "pending")
        records.set_tags(master, item, ["chosen"], "user_verified")
        master.commit()
    result = _wait(service, service.call("documents.enrich", {"filter": {"tag": "chosen"}}))
    assert result["done"] == 1 and _statuses(waiting, "ai_status").count("pending") == 1


def test_the_commands_take_the_limits(waiting: Box, model: Any, capsys: pytest.CaptureFixture[str]) -> None:
    from caixa import cli

    settings.save(waiting, {"documents.enrich": True, "summaries.provider": "endpoint",
                            "summaries.endpoint": model.endpoint, "summaries.model": "stand-in"})  # fmt: skip
    root = str(waiting.root)
    assert cli.main(["documents", "enrich", "--max-documents", "1", "--box", root]) == 0
    said = capsys.readouterr().out
    assert "Stopped by documents: 2 left" in said
    assert cli.main(["documents", "enrich", "--max-minutes", "5", "--tag", "nothing", "--box", root]) == 0
