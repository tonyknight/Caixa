"""Summary trials (PDF-Maintenance ticket 20261206-02, R19, R20, D5, D6): a model writes summaries for up to 100
chosen documents and nothing is saved to the documents; the user reads them, may try another model, and keeps
the ones they like, which adds the summary and changes nothing else."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.documents import records
from caixa.documents.limits import Limits
from caixa.documents.trials import TrialError, Trials, keep, run_trial
from organized_family import build_organized, respond
from stub_server import StubServer

WATER = "(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf"


@pytest.fixture
def model() -> Iterator[StubServer]:
    server = StubServer()
    server.respond = respond
    yield server
    server.close()


@pytest.fixture
def box(tmp_path: Path, model: StubServer) -> Box:
    family = build_organized(tmp_path / "organized")
    made = Box.create(tmp_path / "Box", name="Our box")
    settings.save(made, {"workers": 1, "documents.ocr": False, "summaries.provider": "endpoint",
                         "summaries.endpoint": model.endpoint, "summaries.model": "stand-in"})  # fmt: skip
    PdfCollector().run(made, family.root, {"workers": 1, "organized_only": True}, lambda step: None)
    return made


def _ids(box: Box) -> list[str]:
    with box.master() as master:
        return [d["item_id"] for d in records.list_documents(master)]


def _everything(box: Box) -> dict[str, list[tuple[Any, ...]]]:
    """Every table a trial or a keep could touch, whole: only `summary` and `summary_model` may differ."""
    with box.master() as master:
        db = master.connection
        found = {}
        for table in ("document_fields", "document_tags", "document_runs", "item_people", "tags", "authors", "document_pages"):
            found[table] = sorted(tuple(map(str, r)) for r in db.execute(f"SELECT * FROM {table}"))
        columns = [r[1] for r in db.execute("PRAGMA table_info(documents)") if r[1] not in ("summary", "summary_model", "updated_at")]
        found["documents"] = sorted(tuple(map(str, r)) for r in db.execute(f"SELECT {', '.join(columns)} FROM documents"))
    return found


def test_a_trial_writes_nothing_to_the_documents(box: Box) -> None:
    before = _everything(box)
    with box.master() as master:
        summaries = [d["summary"] for d in records.list_documents(master)]
    done = run_trial(box, _ids(box))
    assert done["done"] == 4 and done["remaining"] == 0 and done["provider"] == "endpoint" and done["model"] == "stand-in"
    assert _everything(box) == before
    with box.master() as master:
        assert [d["summary"] for d in records.list_documents(master)] == summaries  # (still none)


def test_each_row_has_the_summary_and_how_the_models_date_and_author_compare_with_the_name(box: Box) -> None:
    done = run_trial(box, _ids(box))
    with Trials.open(box, read_only=True) as trials:
        rows = trials.rows(done["trial"])
        listed = trials.trials()
    assert len(rows) == 4 and all(r["summary"] and not r["error"] for r in rows)
    assert all(r["date_agrees"] in (0, 1, None) and r["author_agrees"] in (0, 1, None) for r in rows)
    assert listed[0]["id"] == done["trial"] and listed[0]["rows"] == 4 and listed[0]["provider"] == "endpoint"
    assert set(listed[0]["agreement"]) == {"date", "author"} and listed[0]["agreement"]["date"]["of"] >= 1
    assert listed[0]["kept"] == 0


def test_keeping_adds_the_summary_and_changes_nothing_else_and_asks_no_model(box: Box, model: StubServer) -> None:
    done = run_trial(box, _ids(box))
    before = _everything(box)
    asked = len(model.requests)
    kept = keep(box, done["trial"])
    assert kept == {"kept": 4, "trial": done["trial"], "model": "stand-in"}
    assert len(model.requests) == asked  # (the trial's words, not another asking)
    assert _everything(box) == before  # names, dates, authors, tags, type, category, links, files: as they were
    with box.master() as master:
        found = records.list_documents(master)
    assert all(d["summary"] and d["summary_model"] == "stand-in" for d in found)
    assert all(not d["type"] and not d["category"] for d in found)  # (a summary only)


def test_only_the_rows_chosen_are_kept_and_keeping_twice_is_the_same(box: Box) -> None:
    ids = _ids(box)
    done = run_trial(box, ids)
    assert keep(box, done["trial"], ids[:1])["kept"] == 1
    assert keep(box, done["trial"], ids[:1])["kept"] == 1
    with box.master() as master:
        summarised = [d for d in records.list_documents(master) if d["summary"]]
    assert [d["item_id"] for d in summarised] == ids[:1]
    with Trials.open(box, read_only=True) as trials:
        assert trials.trials()[0]["kept"] == 1
        assert [r["item_id"] for r in trials.rows(done["trial"]) if r["kept"]] == ids[:1]


def test_a_second_trial_with_another_model_covers_the_same_documents(box: Box) -> None:
    ids = _ids(box)
    first = run_trial(box, ids)
    second = run_trial(box, ids, model="other-model")
    assert second["trial"] != first["trial"] and second["model"] == "other-model"
    with Trials.open(box, read_only=True) as trials:
        assert [t["model"] for t in trials.trials()] == ["other-model", "stand-in"]  # (newest first)
        assert {r["item_id"] for r in trials.rows(first["trial"])} == {r["item_id"] for r in trials.rows(second["trial"])}
    assert keep(box, second["trial"])["model"] == "other-model"  # (kept from the one chosen)


def test_a_trial_reads_at_most_a_hundred_documents(box: Box) -> None:
    with pytest.raises(TrialError, match="at most 100"):
        run_trial(box, [f"x{n}" for n in range(101)])
    with pytest.raises(TrialError, match="Choose"):
        run_trial(box, [])


def test_a_document_that_does_not_exist_or_has_no_text_gets_a_row_that_says_so(box: Box) -> None:
    done = run_trial(box, [*_ids(box)[:1], "not-a-document"])
    with Trials.open(box, read_only=True) as trials:
        rows = {r["item_id"]: r for r in trials.rows(done["trial"])}
    assert rows["not-a-document"]["error"] and not rows["not-a-document"]["summary"]
    assert keep(box, done["trial"])["kept"] == 1  # (the row with no summary is never kept)


def test_a_model_that_cannot_be_used_makes_no_trial_and_says_why(box: Box) -> None:
    settings.save(box, {"summaries.provider": "endpoint", "summaries.endpoint": "https://api.example.com/v1"})
    told = run_trial(box, _ids(box))
    assert told["reason"] == "remote" and told["done"] == 0 and "trial" not in told
    settings.save(box, {"documents.enrich": False})
    assert run_trial(box, _ids(box))["reason"] in ("off", "remote")
    with Trials.open(box, read_only=True) as trials:
        assert trials.trials() == []


def test_apple_intelligence_is_a_choice_and_where_it_is_absent_it_says_so(box: Box) -> None:
    told = run_trial(box, _ids(box), provider="apple")
    assert told["reason"] == "unavailable" and told["done"] == 0


def test_a_trial_is_boxed_like_the_other_runs_and_uses_the_workers(box: Box) -> None:
    ids = _ids(box)
    assert (lambda r: (r["done"], r["remaining"], r["stopped_by"]))(run_trial(box, ids, limits=Limits(max_documents=1))) == (1, 3, "documents")
    settings.save(box, {"workers": 3})
    done = run_trial(box, ids)
    assert done["done"] == 4 and done["workers"] == 3


def test_advisory_reading_no_longer_writes_a_type_or_a_category(box: Box) -> None:
    from caixa.documents.enrich import enrich_documents

    enrich_documents(box, advisory=True)
    with box.master() as master:
        found = records.list_documents(master)
    assert all(d["summary"] for d in found) and all(not d["type"] and not d["category"] for d in found)


# --- The service and the commands (T02) --------------------------------------------------------------------------


def _service(box: Box, read_only: bool = False) -> Any:
    from caixa.service import Service

    service = Service(read_only=read_only)
    service.box_open(str(box.root))
    return service


def test_the_trial_is_a_job_and_the_review_is_calls(box: Box) -> None:
    ids = _ids(box)
    service = _service(box)
    try:
        job = service.call("documents.summaries.try", {"item_ids": ids})
        done = service.wait(job["id"], 120)
        assert done["status"] == "done", done["error"]
        trial = done["result"]["trial"]
        told = service.call("documents.summaries.trials", {})
        assert told["trials"][0]["id"] == trial and told["trials"][0]["rows"] == 4
        rows = service.call("documents.summaries.trials", {"trial": trial})["rows"]
        assert {r["filename"] for r in rows} >= {WATER} and all(r["summary"] and r["name_date"] for r in rows)
        assert service.call("documents.summaries.keep", {"trial": trial, "item_ids": ids[:2]})["kept"] == 2
        assert service.call("documents.summaries.trials", {})["trials"][0]["kept"] == 2
    finally:
        service.close()


def test_the_trial_can_be_asked_for_by_identity_and_is_refused_when_empty_or_too_big(box: Box) -> None:
    from caixa.service import ServiceError

    service = _service(box)
    try:
        job = service.call("documents.summaries.try", {"identities": ["Águas do Vale"]})
        done = service.wait(job["id"], 120)
        assert done["status"] == "done" and done["result"]["done"] >= 1
        for params in ({}, {"item_ids": []}, {"item_ids": [f"x{n}" for n in range(101)]}, {"item_ids": ["a"], "provider": "cloud"}):
            with pytest.raises(ServiceError) as refused:
                service.call("documents.summaries.try", params)
            assert refused.value.kind == "invalid_params", params
        with pytest.raises(ServiceError) as refused:
            service.call("documents.summaries.keep", {"trial": 999})
        assert refused.value.kind == "invalid_params"
    finally:
        service.close()


def test_a_box_open_read_only_can_read_the_trials_and_nothing_more(box: Box) -> None:
    from caixa.service import ServiceError

    run_trial(box, _ids(box))
    quiet = _service(box, read_only=True)
    try:
        assert len(quiet.call("documents.summaries.trials", {})["trials"]) == 1
        for call, params in (("documents.summaries.try", {"item_ids": ["a"]}), ("documents.summaries.keep", {"trial": 1})):
            with pytest.raises(ServiceError) as refused:
                quiet.call(call, params)
            assert refused.value.kind == "read_only"
    finally:
        quiet.close()


def test_the_commands(box: Box, capsys: pytest.CaptureFixture[str]) -> None:
    import json

    from caixa import cli

    root = str(box.root)
    assert cli.main(["documents", "summary-try", "--identity", "Águas do Vale", "--box", root]) == 0
    said = capsys.readouterr().out
    assert "trial 1" in said and "stand-in" in said
    assert cli.main(["documents", "summary-trials", "--box", root]) == 0
    assert "trial 1" in capsys.readouterr().out
    assert cli.main(["documents", "summary-trials", "1", "--box", root]) == 0
    assert WATER in capsys.readouterr().out
    assert cli.main(["documents", "summary-keep", "1", "--box", root]) == 0
    assert "kept" in capsys.readouterr().out
    assert cli.main(["documents", "summary-trials", "--box", root, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["trials"][0]["kept"] >= 1
    assert cli.main(["documents", "summary-keep", "99", "--box", root]) == 1
