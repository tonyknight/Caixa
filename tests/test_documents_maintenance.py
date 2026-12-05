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


# --- The candidates, the estimates and the readiness (T02) ------------------------------------------------


def _named_pdf(path: Path, line: str) -> None:
    import pymupdf

    path.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), line)
    document.save(path)
    document.close()


@pytest.fixture
def mixed(pdf_family: PdfFamily, tmp_path: Path) -> Box:
    """Scans waiting for OCR (OCR is off), ordinary documents not read by a model, and two organized ones."""
    from caixa import settings

    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"documents.ocr": False, "documents.enrich": False, "workers": 1})
    plain = tmp_path / "plain"
    plain.mkdir()
    for name in ("scan_00482.pdf", "2024-11 Banco Atlântico Checking Statement.pdf"):
        shutil.copyfile(pdf_family.root / name, plain / name)
    PdfCollector().run(box, plain, {"workers": 1}, lambda step: None)
    named = tmp_path / "named"
    _named_pdf(named / "(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf", "Water bill")
    _named_pdf(named / "(2021) Lease (Rui Pereira).pdf", "Lease")
    PdfCollector().run(box, named, {"workers": 1, "organized_only": True}, lambda step: None)
    return box


def test_text_candidates_are_the_documents_whose_pages_still_need_ocr(mixed: Box) -> None:
    from caixa.documents import maintenance

    found = maintenance.candidates(mixed, "text")
    names = {c["title"] or c["filename"] for c in found["candidates"]}
    assert found["queue"] == "text" and any("scan_00482" in n for n in names)
    assert not any("Checking Statement" in n for n in names)  # (its text is already text)
    scan = next(c for c in found["candidates"] if "scan_00482" in c["filename"])
    assert scan["pages"] >= 1 and "needs OCR" in scan["why"]
    assert found["totals"]["documents"] == len(found["candidates"]) and found["totals"]["pages"] >= scan["pages"]


def test_reading_candidates_are_the_unread_and_the_organized_not_yet_read_advisorily(mixed: Box) -> None:
    from caixa.documents import maintenance

    found = maintenance.candidates(mixed, "reading")
    why = {c["filename"]: c["why"] for c in found["candidates"]}
    assert found["totals"]["organized"] == 2  # (the two organized ones; the others are read in full)
    assert "organized" in why["(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf"]
    assert "not read" in why["scan_00482.pdf"]
    with mixed.master() as master:  # (an advisory reading leaves an enrich run: it is no longer a candidate)
        item = next(d["item_id"] for d in records.list_documents(master) if d["original_filename"].startswith("(2021)"))
        records.add_run(master, item, "enrich", "completed", report={"advisory": True, "seconds": 3.0})
        master.commit()
    again = {c["filename"] for c in maintenance.candidates(mixed, "reading")["candidates"]}
    assert "(2021) Lease (Rui Pereira).pdf" not in again


def test_filters_narrow_the_candidates(mixed: Box) -> None:
    from caixa.documents import maintenance

    everything = maintenance.candidates(mixed, "reading")["candidates"]
    only_2024 = maintenance.candidates(mixed, "reading", years=(2024, 2024))["candidates"]
    assert 0 < len(only_2024) < len(everything)
    assert all(c["year"] == "2024" for c in only_2024)
    chosen = [everything[0]["item_id"]]
    assert [c["item_id"] for c in maintenance.candidates(mixed, "reading", item_ids=chosen)["candidates"]] == chosen
    tagged = maintenance.candidates(mixed, "reading", tag="utilities")["candidates"]
    assert [c["filename"] for c in tagged] == ["(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf"]
    assert maintenance.candidates(mixed, "reading", identity="Rui Pereira")["candidates"][0]["filename"].startswith("(2021)")


def test_the_estimate_rests_on_earlier_runs_and_on_defaults_before_any(mixed: Box) -> None:
    from caixa.documents import maintenance

    first = maintenance.candidates(mixed, "text")
    assert first["basis"]["per_page"] == maintenance.DEFAULT_SECONDS_PER_PAGE and first["basis"]["measured"]["ocr"] == 0
    assert first["totals"]["seconds"] == pytest.approx(first["totals"]["pages"] * maintenance.DEFAULT_SECONDS_PER_PAGE)
    with mixed.master() as master:
        item = records.list_documents(master)[0]["item_id"]
        for seconds, pages in ((10.0, 2), (30.0, 3), (400.0, 4)):  # (the median is 10 s per page: 5, 10, 100)
            records.add_run(master, item, "ocr", "done", report={"seconds": seconds, "pages": pages})
        records.add_run(master, item, "enrich", "completed", report={"seconds": 8.0})
        records.add_run(master, item, "enrich", "completed", report={"seconds": 12.0})
        master.commit()
    second = maintenance.candidates(mixed, "text")
    assert second["basis"]["per_page"] == pytest.approx(10.0) and second["basis"]["measured"]["ocr"] == 3
    assert maintenance.candidates(mixed, "reading")["basis"]["per_document"] == pytest.approx(10.0)


def test_readiness_counts_text_summaries_and_embeddings(mixed: Box) -> None:
    from caixa.documents import maintenance

    ready = maintenance.readiness(mixed)
    assert ready["documents"] == 4 and ready["with_text"] >= 3  # (the scans have no text until OCR)
    assert ready["with_summary"] == 0 and ready["with_embeddings"] == 0


# --- The service method and the command (T03) --------------------------------------------------------------


def test_the_service_answers_both_queues_and_the_readiness_even_when_read_only(mixed: Box) -> None:
    from caixa.service import Service

    service = Service(read_only=True)
    try:
        service.box_open(str(mixed.root))
        told = service.call("maintenance.documents", {})
        assert set(told) == {"text", "reading", "readiness"} and told["readiness"]["documents"] == 4
        assert told["text"]["totals"]["documents"] >= 1 and told["reading"]["totals"]["documents"] >= 3
        only = service.call("maintenance.documents", {"queue": "reading", "year_from": 2024, "year_to": 2024})
        assert set(only) == {"reading", "readiness"}
        assert all(c["year"] == "2024" for c in only["reading"]["candidates"])
        from caixa.service import ServiceError

        with pytest.raises(ServiceError) as refused:
            service.call("maintenance.documents", {"queue": "everything"})
        assert refused.value.kind == "invalid_params"
    finally:
        service.close()


def test_the_command_says_it_in_words_and_in_json(mixed: Box, capsys: pytest.CaptureFixture[str]) -> None:
    import json

    from caixa import cli

    root = str(mixed.root)
    assert cli.main(["documents", "maintenance", "--box", root]) == 0
    said = capsys.readouterr().out
    assert "Text:" in said and "Reading:" in said and "ready for Phase 2" in said.lower() or "Phase 2" in said
    assert cli.main(["documents", "maintenance", "--queue", "text", "--tag", "nothing", "--box", root, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["text"]["totals"]["documents"] == 0 and "reading" not in data


# --- The tools the tab shows (ticket 04, T01) --------------------------------------------------------------------


def test_the_tools_say_whether_ocr_and_a_model_can_be_used(mixed: Box, model: Any) -> None:
    from caixa import settings
    from caixa.documents import maintenance

    told = maintenance.tools(mixed)
    assert set(told) == {"ocr", "model"}
    assert told["ocr"]["ready"] is OCR and isinstance(told["ocr"]["versions"], dict) and "languages" in told["ocr"]
    assert told["model"]["available"] is False and told["model"]["reason"]  # (documents.enrich is off in this box)
    settings.save(mixed, {"documents.enrich": True, "summaries.provider": "endpoint",
                          "summaries.endpoint": model.endpoint, "summaries.model": "stand-in"})  # fmt: skip
    ready = maintenance.tools(mixed)["model"]
    assert ready == {"available": True, "provider": "endpoint", "model": "stand-in"}


def test_the_service_and_the_command_give_the_tools(mixed: Box, capsys: pytest.CaptureFixture[str]) -> None:
    import json

    from caixa import cli
    from caixa.service import Service

    service = Service(read_only=True)
    try:
        service.box_open(str(mixed.root))
        assert set(service.call("maintenance.tools", {})) == {"ocr", "model"}
    finally:
        service.close()
    assert cli.main(["documents", "maintenance", "--tools", "--box", str(mixed.root), "--json"]) == 0
    assert set(json.loads(capsys.readouterr().out)["tools"]) == {"ocr", "model"}
    assert cli.main(["documents", "maintenance", "--tools", "--box", str(mixed.root)]) == 0
    said = capsys.readouterr().out
    assert "OCR:" in said and "Model:" in said
