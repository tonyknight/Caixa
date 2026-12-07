"""Ungrouping documents (a maintainer's request, 2026-12-04): a generic author such as Cover or Misc grouped
documents that have nothing to do with each other. They have no author after all: they are filed in
Unrecognized, nothing read from them gives them an author again, and the owner says who wrote each in the PDF
page. An author left with no document goes, and so does an identity nobody touched that was made for it."""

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


def _grouped(service: Service) -> list[str]:
    return [i for i, d in _docs(service).items() if d["author"] and d["date"]]


def test_ungrouped_documents_have_no_author_and_wait_in_unrecognized(service: Service) -> None:
    ids = _grouped(service)[:2]
    done = service.call("documents.ungroup", {"item_ids": ids})
    assert done["ungrouped"] == 2 and done["failed"] == []
    after = _docs(service)
    for item in ids:
        assert not after[item]["author"]
        assert "/Unrecognized/" in after[item]["file_path"]
        assert (service._require_box().root / after[item]["file_path"]).is_file()


def test_every_document_of_a_named_author_is_ungrouped_and_the_name_is_forgotten(service: Service) -> None:
    author = _docs(service)[_grouped(service)[0]]["author"]
    belonging = [i for i, d in _docs(service).items() if d["author"] == author]
    done = service.call("documents.ungroup", {"authors": [author]})
    assert done["ungrouped"] == len(belonging)
    after = _docs(service)
    assert all(not after[i]["author"] for i in belonging)
    assert all(d["author"] != author for d in after.values())
    with service._require_box().master() as master:
        assert master.connection.execute("SELECT COUNT(*) FROM authors WHERE name = ?", (author,)).fetchone()[0] == 0
        waiting = master.connection.execute(
            "SELECT COUNT(*) FROM found_names WHERE source = 'author' AND name = ?", (author,)
        ).fetchone()[0]
    assert waiting == 0


def test_an_identity_nobody_touched_that_was_made_for_the_author_goes_with_it(service: Service) -> None:
    item = _grouped(service)[0]
    service.call("documents.update", {"item_id": item, "author": "Cover"})  # (makes the identity Cover)
    with service._require_box().master() as master:
        assert "Cover" in [p.name for p in master.people()]
    service.call("documents.ungroup", {"authors": ["Cover"]})
    with service._require_box().master() as master:
        assert "Cover" not in [p.name for p in master.people()]


def test_an_identity_that_was_sorted_stays(service: Service) -> None:
    item = _grouped(service)[0]
    service.call("documents.update", {"item_id": item, "author": "Banco Aurora"})
    with service._require_box().master() as master:
        person = master.person_id("Banco Aurora")
        master.set_category([person], "business")
        master.commit()
    service.call("documents.ungroup", {"item_ids": [item]})
    with service._require_box().master() as master:
        assert "Banco Aurora" in [p.name for p in master.people()]
    assert not _docs(service)[item]["author"]


def test_nothing_read_from_the_document_gives_it_an_author_again(service: Service) -> None:
    item = _grouped(service)[0]
    service.call("documents.ungroup", {"item_ids": [item]})
    from caixa.documents import author_knowledge, records
    from caixa.documents.reconcile import decide, known_authors

    box = service._require_box()
    with box.master() as master:
        document = records.get_document(master, item)
        decision = decide(
            document["fields"], {}, known_authors(master), ai_ok=True,
            fallback_title="x", knowledge=author_knowledge.load(box),
        )
    assert decision.author is None and "no_author" in decision.reasons


def test_a_correction_gives_an_ungrouped_document_an_author_and_files_it(service: Service) -> None:
    item = _grouped(service)[0]
    service.call("documents.ungroup", {"item_ids": [item]})
    done = service.call("documents.update", {"item_id": item, "author": "Banco Aurora", "date": "2021-03-04"})
    assert done["document"]["author"] == "Banco Aurora"
    assert "/Unrecognized/" not in done["document"]["file_path"]


def test_nothing_named_is_refused_and_an_unknown_author_is_told(service: Service) -> None:
    with pytest.raises(ServiceError) as refused:
        service.call("documents.ungroup", {})
    assert refused.value.kind == "invalid_params"
    told = service.call("documents.ungroup", {"authors": ["Nobody At All"]})
    assert told["ungrouped"] == 0 and told["failed"][0]["item_id"] == "Nobody At All"


def test_a_title_given_to_a_document_still_waiting_shows_at_once(service: Service) -> None:
    item = _grouped(service)[0]
    service.call("documents.ungroup", {"item_ids": [item]})
    done = service.call("documents.update", {"item_id": item, "title": "Brand New Title", "date": "2021-03"})
    assert done["document"]["title"] == "Brand New Title" and done["document"]["date"] == "2021-03"
    assert not done["document"]["author"] and "/Unrecognized/" in done["document"]["file_path"]
