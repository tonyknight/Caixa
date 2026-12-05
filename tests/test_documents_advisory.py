"""Advisory reading of organized documents (PDF-Maintenance ticket 20261205-03, R3, R4 and R6, D3): the model
adds a summary, a type and a category, and its own date and author beside the name's; it never changes
what the name says, and the value report says how often it agrees."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator, Optional

import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.documents import records
from organized_family import build_organized, respond
from stub_server import StubServer


@pytest.fixture
def model() -> Iterator[StubServer]:
    server = StubServer()
    server.respond = respond  # (the fixtures' `apple` answers; it also offers a tag, which must not be kept)
    yield server
    server.close()


@pytest.fixture
def box(tmp_path: Path, model: StubServer) -> Box:
    """The organized family imported as the owner's own: three qualify, none is read by a model."""
    family = build_organized(tmp_path / "organized")
    made = Box.create(tmp_path / "Box", name="Our box")
    settings.save(made, {"workers": 1, "documents.ocr": False, "summaries.provider": "endpoint",
                         "summaries.endpoint": model.endpoint, "summaries.model": "stand-in"})  # fmt: skip
    PdfCollector().run(made, family.root, {"workers": 1, "organized_only": True}, lambda step: None)
    return made


def _snapshot(box: Box) -> dict[str, dict[str, Any]]:
    """Everything a name says of each document, and what hangs on it: nothing of this may move."""
    with box.master() as master:
        db = master.connection
        found = {}
        for d in records.list_documents(master):
            item = d["item_id"]
            found[d["original_filename"]] = {
                "title": d["title"], "date": d["date"], "author": d["author"], "file_path": d["file_path"],
                "review": d["review"], "precision": d["date_precision"],
                "tags": sorted(r[0] for r in db.execute("SELECT tag FROM document_tags WHERE item_id = ?", (item,))),
                "links": sorted(tuple(r) for r in db.execute("SELECT person_id, role FROM item_people WHERE item_id = ?", (item,))),
            }
    return found


def _fields(box: Box, name: str, source: Optional[str] = None) -> dict[str, list[str]]:
    """A document's facts by name (only those from `source` when given, such as the model's `ai_inference`)."""
    with box.master() as master:
        item = next(d["item_id"] for d in records.list_documents(master) if d["original_filename"] == name)
        found: dict[str, list[str]] = {}
        for row in records.get_document(master, item)["fields"]:
            if source is None or row["source"] == source:
                found.setdefault(row["field"], []).append(row["value"])
        return found


WATER = "(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf"
INSURANCE = "(2021-05-10) Insurance renewal (Seguradora Horizonte) [Insurance].pdf"
DUE = "(2024-04-02) Payment due (Águas do Vale).pdf"


def test_a_plain_reading_leaves_organized_documents_alone(box: Box) -> None:
    from caixa.documents.enrich import enrich_documents

    done = enrich_documents(box)
    assert done["enriched"] == 0 and done["done"] == 0 and done["remaining"] == 0
    assert _snapshot(box)[WATER]["tags"] == ["utilities"]
    assert "model_date" not in _fields(box, WATER)


def test_an_advisory_reading_reads_only_the_organized_documents(box: Box) -> None:
    from caixa.documents.enrich import enrich_documents

    done = enrich_documents(box, advisory=True)
    assert done["enriched"] == 3 and done["done"] == 3 and done["remaining"] == 0
    again = enrich_documents(box, advisory=True)  # (they have been read: nothing waits)
    assert again["enriched"] == 0 and again["done"] == 0


def test_a_reading_that_cannot_start_still_says_done_and_remaining(box: Box) -> None:
    from caixa.documents.enrich import enrich_documents

    settings.save(box, {"documents.enrich": False})
    told = enrich_documents(box, advisory=True)
    assert told["reason"] == "off" and (told["done"], told["remaining"], told["stopped_by"]) == (0, 3, "unavailable")


# --- What an advisory reading records, and what it leaves alone (T02) ------------------------------------------


def test_an_advisory_reading_changes_nothing_of_the_name(box: Box) -> None:
    from caixa.documents.enrich import enrich_documents

    before = _snapshot(box)
    enrich_documents(box, advisory=True)
    assert _snapshot(box) == before  # title, date, author, file, tags, links, review: all as the name had them
    for name in before:
        fields = _fields(box, name, "ai_inference")
        for forbidden in ("author", "date", "title", "tag", "date_kind"):
            assert forbidden not in fields, (name, forbidden)  # (nothing the reconciliation could take for a fact)
    with box.master() as master:
        assert master.connection.execute("SELECT COUNT(*) FROM document_tags WHERE source = 'ai_inference'").fetchone()[0] == 0
    root = box.root
    assert all((root / d["file_path"]).is_file() for d in _documents(box))


def _documents(box: Box) -> list[dict[str, Any]]:
    with box.master() as master:
        return records.list_documents(master)


def test_it_records_the_summary_the_type_the_category_and_the_models_own_date_and_author(box: Box) -> None:
    from caixa.documents.enrich import enrich_documents

    enrich_documents(box, advisory=True)
    insurance = next(d for d in _documents(box) if d["original_filename"] == INSURANCE)
    assert insurance["summary"] and insurance["summary_model"] == "stand-in" and insurance["ai_status"] == "completed"
    assert insurance["type"] == "insurance" and insurance["category"] == "financial"
    fields = _fields(box, INSURANCE)
    assert fields["model_date"] == ["2022-05-10"] and fields["model_author"] == ["Seguradora Horizonte"]
    assert insurance["date"] == "2021-05-10"  # (the name's date stays, whatever the model said)
    with box.master() as master:
        runs = records.get_document(master, insurance["item_id"])["runs"]
    assert [r["report"]["advisory"] for r in runs if r["stage"] == "enrich"] == [True]


def test_reading_an_organized_document_by_its_id_is_advisory_too(box: Box) -> None:
    from caixa.documents.enrich import enrich_documents

    before = _snapshot(box)
    water = next(d["item_id"] for d in _documents(box) if d["original_filename"] == WATER)
    done = enrich_documents(box, item_ids=[water])
    assert done["enriched"] == 1 and _snapshot(box) == before
    assert _fields(box, WATER)["model_date"] == ["2024-03-12"]


def test_an_ordinary_document_is_still_read_in_full(tmp_path: Path, model: StubServer) -> None:
    """The advisory rule is for organized documents only: a leftover read by the model is filed by it, as before."""
    from caixa.documents.enrich import enrich_documents

    family = build_organized(tmp_path / "organized")
    plain = Box.create(tmp_path / "Plain", name="Plain")
    settings.save(plain, {"workers": 1, "documents.ocr": False, "documents.enrich": False, "summaries.provider": "endpoint",
                          "summaries.endpoint": model.endpoint, "summaries.model": "stand-in"})  # fmt: skip
    PdfCollector().run(plain, family.root, {"workers": 1}, lambda step: None)  # (not organized: the model decides)
    settings.save(plain, {"documents.enrich": True})
    done = enrich_documents(plain)
    assert done["enriched"] >= 1
    with plain.master() as master:
        assert master.connection.execute("SELECT COUNT(*) FROM document_tags WHERE source = 'ai_inference'").fetchone()[0] > 0
        assert master.connection.execute("SELECT COUNT(*) FROM document_fields WHERE field = 'model_date'").fetchone()[0] == 0


# --- The value report, the service option and the commands (T03) -----------------------------------------------


def test_the_value_report_counts_agreement_and_lists_the_disagreements(box: Box) -> None:
    from caixa.documents import maintenance
    from caixa.documents.enrich import enrich_documents

    assert maintenance.value(box) == {"read": 0, "date": {"agree": 0, "of": 0}, "author": {"agree": 0, "of": 0},
                                      "disagreements": []}  # fmt: skip
    enrich_documents(box, advisory=True)
    told = maintenance.value(box)
    assert told["read"] == 3 and told["date"] == {"agree": 1, "of": 3} and told["author"] == {"agree": 3, "of": 3}
    assert {(d["field"], d["name"], d["model"]) for d in told["disagreements"]} == {
        ("date", "2021-05-10", "2022-05-10"), ("date", "2024-04-02", "2024-03-12"),
    }
    assert all(d["filename"] and d["item_id"] for d in told["disagreements"])  # (to find them again; no page text)


def test_a_coarser_date_agrees_and_an_author_agrees_by_its_words(box: Box) -> None:
    from caixa.documents import maintenance

    with box.master() as master:  # (the model said only the year; and the author with a company suffix)
        item = next(d["item_id"] for d in records.list_documents(master) if d["original_filename"] == WATER)
        records.add_field(master, item, "model_date", "2024-03", "ai_inference")
        records.add_field(master, item, "model_author", "Águas do Vale SA", "ai_inference")
        master.commit()
    told = maintenance.value(box)
    assert told["read"] == 1 and told["date"] == {"agree": 1, "of": 1} and told["author"] == {"agree": 1, "of": 1}


def test_the_service_reads_advisorily_and_reports_the_value(box: Box) -> None:
    from caixa.service import Service

    service = Service()
    try:
        service.box_open(str(box.root))
        job = service.call("documents.enrich", {"advisory": True, "max_documents": 2})
        done = service.wait(job["id"], 120)
        assert done["status"] == "done", done["error"]
        assert (done["result"]["done"], done["result"]["remaining"], done["result"]["stopped_by"]) == (2, 1, "documents")
        told = service.call("maintenance.value", {})
        assert told["read"] == 2
        filtered = service.call("documents.enrich", {"advisory": True, "filter": {"identity": "Nobody"}})
        assert service.wait(filtered["id"], 120)["result"]["done"] == 0
    finally:
        service.close()


def test_the_commands(box: Box, capsys: pytest.CaptureFixture[str]) -> None:
    import json

    from caixa import cli

    root = str(box.root)
    assert cli.main(["documents", "enrich", "--advisory", "--box", root]) == 0
    assert "3 read" in capsys.readouterr().out
    assert cli.main(["documents", "maintenance", "--value", "--box", root]) == 0
    said = capsys.readouterr().out
    assert "Read by the model: 3" in said and "date 1 of 3" in said and "author 3 of 3" in said
    assert cli.main(["documents", "maintenance", "--value", "--box", root, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["value"]["read"] == 3


# --- The summary shown (T04) -----------------------------------------------------------------------------------


def test_a_row_carries_the_summary_for_the_overlay_and_a_tooltip(box: Box) -> None:
    from caixa.documents.enrich import enrich_documents
    from caixa.documents.pages import draw_documents

    page = box.root / "Documents" / "PDF" / "PDF.html"
    draw_documents(box)
    assert "data-summary=" not in page.read_text(encoding="utf-8")  # (nothing read yet: nothing to show)
    enrich_documents(box, advisory=True)
    draw_documents(box)
    html = page.read_text(encoding="utf-8")
    assert html.count('data-summary-by="stand-in"') == 3
    assert 'data-summary="A document of the synthetic family, read by a stand-in model' in html
    assert 'title="A document of the synthetic family' in html  # (the tooltip of the title link)


def test_the_overlay_shows_the_summary_marked_as_a_models() -> None:
    script = (Path(__file__).resolve().parent.parent / "caixa/documents/templates/document.js").read_text(encoding="utf-8")
    assert 'class="do-summary"' in script and "data-summary-by" in script and "Summary by " in script
    style = (Path(__file__).resolve().parent.parent / "caixa/documents/templates/document.css").read_text(encoding="utf-8")
    assert ".do-summary" in style
