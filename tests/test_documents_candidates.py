"""One document's correction form asks for what is known when it opens (InterfaceUpdates ticket
20261202-04): `documents.candidates`."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest

from caixa.service import Service, ServiceError
from organized_family import OrganizedFamily, build_organized


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    family: OrganizedFamily = build_organized(tmp_path / "organized")
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    made.call("settings.set", {"values": {"documents.ocr": False, "documents.enrich": False}})
    job = made.import_start("pdf", str(family.root), {"organized": True})
    assert made.wait(job["id"], 120)["status"] == "done"
    yield made
    made.close()


def test_a_documents_values_and_candidates_are_told(service: Service) -> None:
    item = service.call("documents.list", {})["documents"][0]["item_id"]
    told = service.call("documents.candidates", {"item_id": item})
    assert set(told["document"]) >= {"item_id", "title", "date", "author", "type"}
    assert told["document"]["item_id"] == item
    assert "date" in told["candidates"]  # (what the file name said, at least)
    assert isinstance(told["types"], list) and told["types"]


def test_an_unknown_document_is_not_found(service: Service) -> None:
    with pytest.raises(ServiceError) as error:
        service.call("documents.candidates", {"item_id": "nothing:here"})
    assert error.value.kind == "not_found"


def test_it_is_a_read_so_a_box_open_read_only_may_ask(service: Service) -> None:
    assert "documents.candidates" in Service.METHODS
    assert not Service.METHODS["documents.candidates"].write
