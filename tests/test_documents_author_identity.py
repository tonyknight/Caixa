"""Correcting a document's author is naming its identity (a maintainer's request, 2026-12-03): a name that is
an identity of the box (its name or one of its aliases) files the document under that identity, and a name that
is not makes a new identity, so the Author field of Correct never leaves a document without one."""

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


def _first(service: Service) -> str:
    return next(i for i, d in _docs(service).items() if d["author"] and d["date"])


def _identity_of(service: Service, author: str) -> Any:
    box = service._require_box()
    with box.master() as master:
        row = master.connection.execute(
            "SELECT p.id, p.name FROM authors a JOIN people p ON p.id = a.person_id WHERE a.name = ?", (author,)
        ).fetchone()
        return tuple(row) if row else None


def _people(service: Service) -> list[str]:
    with service._require_box().master() as master:
        return [p.name for p in master.people()]


def test_the_form_offers_the_identities_the_box_has(service: Service) -> None:
    told = service.call("documents.candidates", {"item_id": _first(service)})
    names = {i["value"] for i in told["identities"]}
    assert "Maria Costa" in names and set(_people(service)) <= names
    assert all("label" in i for i in told["identities"])


def test_a_known_identity_by_its_name_files_the_document_under_it(service: Service) -> None:
    item = _first(service)
    with service._require_box().master() as master:
        person = master.add_person("Banco Aurora")
        master.commit()
    before = _people(service)
    done = service.call("documents.update", {"item_id": item, "author": "Banco Aurora"})
    assert done["document"]["author"] == "Banco Aurora"
    assert "/Banco Aurora/" in done["document"]["file_path"]
    assert _people(service) == before  # (no second identity)
    assert _identity_of(service, "Banco Aurora") == (person, "Banco Aurora")


def test_one_of_an_identitys_aliases_files_it_under_the_identitys_own_name(service: Service) -> None:
    item = _first(service)
    with service._require_box().master() as master:
        person = master.add_person("Banco Aurora")
        master.add_alias(person, "Aurora Bank, N.A.", "name", service="test")
        master.commit()
    done = service.call("documents.update", {"item_id": item, "author": "aurora bank, n.a."})
    assert done["document"]["author"] == "Banco Aurora"
    assert _identity_of(service, "Banco Aurora") == (person, "Banco Aurora")
    assert "Aurora Bank, N.A." not in _people(service)


def test_a_name_that_is_no_identity_makes_one_and_the_document_belongs_to_it(service: Service) -> None:
    item = _first(service)
    assert "Padaria Estrela" not in _people(service)
    done = service.call("documents.update", {"item_id": item, "author": "Padaria Estrela"})
    assert done["document"]["author"] == "Padaria Estrela"
    assert "Padaria Estrela" in _people(service)
    found = _identity_of(service, "Padaria Estrela")
    assert found is not None and found[1] == "Padaria Estrela"
    with service._require_box().master() as master:  # (it is not left waiting as a name to match)
        waiting = master.connection.execute(
            "SELECT COUNT(*) FROM found_names WHERE source = 'author' AND status = 'pending' AND name = ?",
            ("Padaria Estrela",),
        ).fetchone()[0]
    assert waiting == 0


def test_several_documents_given_one_new_name_make_one_identity(service: Service) -> None:
    ids = [i for i, d in _docs(service).items() if d["author"] and d["date"]][:3]
    service.call("documents.update.many", {"item_ids": ids, "author": "Padaria Estrela"})
    assert _people(service).count("Padaria Estrela") == 1
    assert {_docs(service)[i]["author"] for i in ids} == {"Padaria Estrela"}


def test_a_name_two_identities_share_is_refused_and_nothing_changes(service: Service) -> None:
    item = _first(service)
    with service._require_box().master() as master:
        one, two = master.add_person("Banco Aurora"), master.add_person("Aurora SA")
        master.add_alias(one, "Aurora", "name", service="test")
        master.add_alias(two, "Aurora", "name", service="other")
        master.commit()
    before = _docs(service)
    with pytest.raises(ServiceError) as refused:
        service.call("documents.update", {"item_id": item, "author": "Aurora"})
    assert refused.value.kind == "invalid_params" and "More than one identity" in str(refused.value)
    assert _docs(service) == before


def test_a_name_kept_as_a_tag_is_matched_when_the_owner_names_it_as_the_author(service: Service) -> None:
    item = _first(service)
    service.call("documents.update", {"item_id": item, "author": "Padaria Estrela"})
    other = next(i for i, d in _docs(service).items() if i != item and d["author"] and d["date"])
    with service._require_box().master() as master:
        master.connection.execute(
            "INSERT OR REPLACE INTO found_names (name, normalized, source, status, created_at) "
            "VALUES ('Casa Verde', 'casa verde', 'author', 'tag', '2026-01-01')"
        )
        master.commit()
    service.call("documents.update", {"item_id": other, "author": "Casa Verde"})
    assert _identity_of(service, "Casa Verde") is not None
    with service._require_box().master() as master:
        status = master.connection.execute(
            "SELECT status FROM found_names WHERE source = 'author' AND normalized = 'casa verde'"
        ).fetchone()[0]
    assert status == "matched"
