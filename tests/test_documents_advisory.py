"""Advisory reading of organized documents (PDF-Maintenance ticket 20261205-03, R3, R4 and R6, D3): the model
adds a summary, a type and a category, and its own date and author beside the name's; it never changes
what the name says, and the value report says how often it agrees."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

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


def _fields(box: Box, name: str) -> dict[str, list[str]]:
    with box.master() as master:
        item = next(d["item_id"] for d in records.list_documents(master) if d["original_filename"] == name)
        found: dict[str, list[str]] = {}
        for row in records.get_document(master, item)["fields"]:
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
