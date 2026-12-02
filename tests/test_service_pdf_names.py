"""A PDF name nobody has matched is handled like a handle nobody named (InterfaceUpdates, ticket
20261202-03): `people.link`, `people.join` and `people.delete` with the service `PDF`."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa.box import Box
from caixa.service import Service, ServiceError
from organized_family import OrganizedFamily, build_organized

PDF = "Documents/PDF"
BANK = "Banco Atlântico"
STATEMENT = "(2024-03) Statement (Banco Atlântico) [Banking] [Joint].pdf"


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


def _found(service: Service, name: str) -> tuple[str, Any]:
    with service._require_box().master() as master:
        row = master.connection.execute(
            "SELECT status, person_id FROM found_names WHERE source = 'author' AND name = ?",
            (name,),
        ).fetchone()
    return str(row[0]), row[1]


def _path(service: Service) -> str:
    with service._require_box().master() as master:
        return str(master.connection.execute(
            "SELECT i.file_path FROM documents d JOIN items i ON i.id = d.item_id "
            "WHERE d.original_filename = ?", (STATEMENT,)
        ).fetchone()[0])


def _person(service: Service, name: str) -> int:
    return next(p["id"] for p in service.call("people.list", {})["people"] if p["name"] == name)


def test_linking_a_pdf_name_to_a_known_identity_matches_it(service: Service) -> None:
    with service._require_box().master() as master:
        group = master.add_person("Grupo Atlântico")
        master.commit()
    service.call("people.link", {"service": "PDF", "identifier": BANK, "person": group})
    assert _found(service, BANK) == ("matched", group)
    assert _path(service).startswith(f"{PDF}/2024/Grupo Atlântico/")


def test_linking_it_to_a_new_name_makes_the_identity(service: Service) -> None:
    service.call("people.link", {"service": "PDF", "identifier": BANK, "person": "Atlantic Bank"})
    status, person = _found(service, BANK)
    assert status == "matched" and person == _person(service, "Atlantic Bank")
    assert _path(service).startswith(f"{PDF}/2024/Atlantic Bank/")


def test_dropping_a_pdf_name_on_a_person_matches_it(service: Service) -> None:
    with service._require_box().master() as master:
        group = master.add_person("Grupo Atlântico")
        master.commit()
    done = service.call("people.join", {"target": group,
                                        "handles": [{"service": "PDF", "identifier": BANK}]})  # fmt: skip
    assert done["joined"] == 1 and _found(service, BANK) == ("matched", group)


def test_dropping_a_person_on_a_pdf_name_names_it(service: Service) -> None:
    with service._require_box().master() as master:
        ana = master.add_person("Ana Costa")
        master.commit()
    service.call("people.join", {
        "name": BANK, "target_handles": [{"service": "PDF", "identifier": BANK}], "people": [ana],
    })
    status, person = _found(service, BANK)
    assert status == "matched" and person == _person(service, BANK)


def test_an_unknown_pdf_name_is_not_found(service: Service) -> None:
    with pytest.raises(ServiceError) as error:
        service.call("people.link", {"service": "PDF", "identifier": "Nobody", "person": "Ana"})
    assert error.value.kind == "not_found"
    assert "Ana" not in {p["name"] for p in service.call("people.list", {})["people"]}  # none made


def test_a_pdf_name_cannot_be_deleted_as_a_handle(service: Service) -> None:
    with pytest.raises(ServiceError) as error:
        service.call("people.delete", {"handles": [{"service": "PDF", "identifier": BANK}]})
    assert "Names to match" in str(error.value)
    assert _found(service, BANK)[0] == "pending"


def test_the_documents_are_linked_to_the_identity_before_the_pages_are_redrawn(
    service: Service,
) -> None:
    service.call("people.link", {"service": "PDF", "identifier": BANK, "person": "Atlantic Bank"})
    with service._require_box().master() as master:
        linked = {
            str(r[0])
            for r in master.connection.execute(
                "SELECT p.name FROM item_people ip JOIN people p ON p.id = ip.person_id "
                "WHERE ip.role = 'author'"
            )
        }
    assert "Atlantic Bank" in linked  # the redraw that follows then has them to draw
