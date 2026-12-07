"""Correcting several documents at once (a maintainer's request, 2026-12-03): the values the owner typed
are written to each selected document, and only those; the others are left as they are."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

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


def _docs(service: Service) -> dict[str, dict[str, Any]]:
    return {d["item_id"]: d for d in service.call("documents.list", {})["documents"]}


def _three(service: Service) -> list[str]:
    return [i for i, d in _docs(service).items() if d["author"] and d["date"]][:3]


def test_only_the_typed_fields_change_on_each_selected_document(service: Service) -> None:
    ids = _three(service)
    before = _docs(service)
    done = service.call("documents.update.many", {"item_ids": ids, "author": "Grupo Horizonte"})
    assert done["updated"] == 3 and done["failed"] == []
    after = _docs(service)
    for item in ids:
        assert after[item]["author"] == "Grupo Horizonte"
        assert after[item]["file_path"].startswith("Documents/PDF/") and "/Grupo Horizonte/" in after[item]["file_path"]
        assert after[item]["date"] == before[item]["date"]  # not typed: not touched
        assert after[item]["title"] == before[item]["title"]
        assert after[item]["type"] == before[item]["type"]


def test_a_date_alone_leaves_the_author_and_title(service: Service) -> None:
    ids = _three(service)
    before = _docs(service)
    service.call("documents.update.many", {"item_ids": ids, "date": "2020-05"})
    after = _docs(service)
    for item in ids:
        assert after[item]["date"] == "2020-05"
        assert after[item]["author"] == before[item]["author"]
        assert after[item]["title"] == before[item]["title"]


def test_a_value_that_cannot_be_used_changes_nothing(service: Service) -> None:
    ids = _three(service)
    before = _docs(service)
    with pytest.raises(ServiceError) as refused:
        service.call("documents.update.many", {"item_ids": ids, "date": "soon", "author": "Nobody"})
    assert refused.value.kind == "invalid_params"
    assert _docs(service) == before


def test_nothing_typed_is_refused(service: Service) -> None:
    with pytest.raises(ServiceError) as refused:
        service.call("documents.update.many", {"item_ids": _three(service)})
    assert refused.value.kind == "invalid_params"


def test_one_that_is_not_there_is_told_and_the_rest_are_done(service: Service) -> None:
    ids = _three(service)[:2]
    done = service.call("documents.update.many", {"item_ids": [*ids, "pdf:missing"], "author": "Grupo Horizonte"})
    assert done["updated"] == 2 and [f["item_id"] for f in done["failed"]] == ["pdf:missing"]
    assert all(_docs(service)[i]["author"] == "Grupo Horizonte" for i in ids)


def test_it_is_a_write(service: Service) -> None:
    assert Service.METHODS["documents.update.many"].write
