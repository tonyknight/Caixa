"""Who needs OCR, a summary or an embedding, by identity (PDF-Maintenance ticket 20261206-01, R17, R18, D7): the
documents and pages each identity has waiting, the time divided by the Workers setting, and runs limited to the
identities chosen."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.documents import maintenance
from caixa.documents.embeddings import embed_documents
from caixa.documents.pdf import ocr
from stub_server import StubServer

needs_ocr = pytest.mark.skipif(not ocr.tools().ready, reason="OCR tools missing here")


@pytest.fixture
def endpoint() -> Iterator[StubServer]:
    import stand_in_embeddings

    server = StubServer()
    server.respond = stand_in_embeddings.respond
    yield server
    server.close()


@pytest.fixture
def box(pdf_family: Any, tmp_path: Path, endpoint: StubServer) -> Box:
    source = tmp_path / "pdfs"
    shutil.copytree(pdf_family.root, source)
    made = Box.create(tmp_path / "Box", name="Our box")
    settings.save(made, {"documents.ocr": False, "documents.enrich": False, "workers": 4})
    PdfCollector().run(made, source, {"workers": 1}, lambda step: None)
    settings.save(made, {"summaries.provider": "endpoint", "summaries.endpoint": endpoint.endpoint, "summaries.model": "reader",
                         "documents.embedding_model": "stand-in-embeddings", "documents.enrich": False})  # fmt: skip
    return made


def _name_one_scan(box: Box) -> str:
    """Give one scan waiting for OCR an author (none of them has one at import here); the author."""
    from datetime import datetime, timezone

    item = maintenance.item_ids(box, "text")[0]
    with box.master() as master:
        db = master.connection
        db.execute("INSERT OR IGNORE INTO authors (name, kind, created_at) VALUES ('Maria Costa', 'person', ?)",
                   (datetime.now(timezone.utc).isoformat(),))  # fmt: skip
        (author,) = db.execute("SELECT id FROM authors WHERE name = 'Maria Costa'").fetchone()
        db.execute("UPDATE documents SET author_id = ? WHERE item_id = ?", (author, item))
        master.commit()
    return "Maria Costa"


def test_the_scans_waiting_for_ocr_are_listed_by_identity_with_the_time_divided_by_the_workers(box: Box) -> None:
    told = maintenance.groups(box, "text")
    whole = maintenance.candidates(box, "text", limit=10**6)
    assert told["task"] == "text" and told["workers"] == 4
    assert told["totals"]["documents"] == whole["totals"]["documents"] > 0
    assert told["totals"]["pages"] == whole["totals"]["pages"]
    assert sum(g["documents"] for g in told["groups"]) == told["totals"]["documents"]
    assert sum(g["pages"] for g in told["groups"]) == told["totals"]["pages"]
    for group in told["groups"]:
        assert group["seconds_with_workers"] == pytest.approx(group["seconds"] / 4)
    assert told["totals"]["seconds_with_workers"] == pytest.approx(told["totals"]["seconds"] / 4)
    counts = [g["documents"] for g in told["groups"]]
    assert counts == sorted(counts, reverse=True)  # (the biggest first)
    assert {"identity", "category", "documents", "pages", "seconds", "seconds_with_workers"} <= set(told["groups"][0])


def test_documents_with_no_identity_are_one_group_with_an_empty_name(box: Box) -> None:
    told = maintenance.groups(box, "text")
    assert "" in {g["identity"] for g in told["groups"]}


def test_one_worker_means_the_whole_time(box: Box) -> None:
    settings.save(box, {"workers": 1})
    told = maintenance.groups(box, "text")
    assert told["workers"] == 1 and told["totals"]["seconds_with_workers"] == told["totals"]["seconds"]


def test_documents_with_text_and_no_summary_are_those_a_summary_waits_for(box: Box) -> None:
    told = maintenance.groups(box, "summary")
    assert 0 < told["totals"]["documents"] <= maintenance.readiness(box)["with_text"]  # (none has a summary; a locked file or a duplicate cannot be read)
    assert all(g["seconds"] == pytest.approx(g["documents"] * told["basis"]["per_document"]) for g in told["groups"])


def test_documents_with_text_and_no_embedding_are_those_the_search_by_meaning_waits_for(box: Box) -> None:
    told = maintenance.groups(box, "embed")
    assert told["totals"]["documents"] == maintenance.readiness(box)["with_text"] > 0
    chosen = maintenance.item_ids(box, "embed", [told["groups"][0]["identity"]])
    assert len(chosen) == told["groups"][0]["documents"]
    embed_documents(box, chosen)
    after = maintenance.groups(box, "embed")
    assert after["totals"]["documents"] == told["totals"]["documents"] - len(chosen)


def test_an_unknown_task_is_refused(box: Box) -> None:
    with pytest.raises(ValueError, match="task"):
        maintenance.groups(box, "dream")


def test_item_ids_are_those_of_the_identities_chosen_and_an_empty_name_is_those_with_none(box: Box) -> None:
    _name_one_scan(box)
    told = maintenance.groups(box, "text")
    named = next(g for g in told["groups"] if g["identity"])
    assert len(maintenance.item_ids(box, "text", [named["identity"]])) == named["documents"]
    nobody = next(g for g in told["groups"] if not g["identity"])
    assert len(maintenance.item_ids(box, "text", [""])) == nobody["documents"]
    both = maintenance.item_ids(box, "text", [named["identity"], ""])
    assert len(both) == named["documents"] + nobody["documents"]
    assert maintenance.item_ids(box, "text", ["Nobody At All"]) == []
    assert len(maintenance.item_ids(box, "text")) == told["totals"]["documents"]  # (no identities: every one)


def test_the_candidates_can_be_narrowed_to_several_identities(box: Box) -> None:
    _name_one_scan(box)
    told = maintenance.groups(box, "text")
    named = [g["identity"] for g in told["groups"] if g["identity"]][:2]
    found = maintenance.candidates(box, "text", identities=named, limit=10**6)
    assert {c["identity"] for c in found["candidates"]} <= set(named)
    assert found["totals"]["documents"] == sum(g["documents"] for g in told["groups"] if g["identity"] in named)


# --- The service, the commands, the runs (T02) -------------------------------------------------------------------


def _service(box: Box, read_only: bool = False) -> Any:
    from caixa.service import Service

    service = Service(read_only=read_only)
    service.box_open(str(box.root))
    return service


def test_the_groups_are_a_read_only_call_with_a_refusal_for_an_unknown_task(box: Box) -> None:
    from caixa.service import ServiceError

    quiet = _service(box, read_only=True)
    try:
        told = quiet.call("maintenance.groups", {"task": "summary"})
        assert told["totals"]["documents"] > 0
        assert set(told["readiness"]) == {"documents", "with_text", "with_summary", "with_embeddings"}  # (the header's numbers)
        with pytest.raises(ServiceError) as refused:
            quiet.call("maintenance.groups", {"task": "dream"})
        assert refused.value.kind == "invalid_params"
    finally:
        quiet.close()


def test_embedding_only_the_identities_chosen(box: Box) -> None:
    told = maintenance.groups(box, "embed")
    chosen = told["groups"][0]
    service = _service(box)
    try:
        job = service.call("documents.embed", {"identities": [chosen["identity"]]})
        done = service.wait(job["id"], 120)
        assert done["status"] == "done", done["error"]
        assert done["result"]["embedded"] == chosen["documents"]
        after = service.call("maintenance.groups", {"task": "embed"})
        assert after["totals"]["documents"] == told["totals"]["documents"] - chosen["documents"]
    finally:
        service.close()


@needs_ocr
def test_ocr_for_only_the_identities_chosen(box: Box) -> None:
    _name_one_scan(box)
    told = maintenance.groups(box, "text")
    chosen = next(g for g in told["groups"] if g["identity"])
    service = _service(box)
    try:
        job = service.call("documents.reprocess", {"identities": [chosen["identity"]]})
        done = service.wait(job["id"], 300)
        assert done["status"] == "done", done["error"]
        assert done["result"]["reprocessed"] == chosen["documents"]
        after = service.call("maintenance.groups", {"task": "text"})
        assert after["totals"]["documents"] < told["totals"]["documents"]  # (the list recounts)
    finally:
        service.close()


def test_a_run_with_no_one_named_is_refused(box: Box) -> None:
    from caixa.service import ServiceError

    service = _service(box)
    try:
        with pytest.raises(ServiceError) as refused:
            service.call("documents.reprocess", {"identities": []})
        assert refused.value.kind == "invalid_params"
    finally:
        service.close()


def test_the_command_lists_who_needs_what(box: Box, capsys: pytest.CaptureFixture[str]) -> None:
    import json

    from caixa import cli

    root = str(box.root)
    assert cli.main(["documents", "maintenance", "--groups", "text", "--box", root]) == 0
    said = capsys.readouterr().out
    assert "with 4 workers" in said and "(no identity)" in said
    assert cli.main(["documents", "maintenance", "--groups", "embed", "--box", root, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["task"] == "embed"
