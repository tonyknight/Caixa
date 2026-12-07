"""Match all that have a suggestion (InterfaceUpdates, ticket 20261202-05, R17): only a name that is
the same as an identity's, or the same without a company suffix, is matched; never a close one."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa.box import Box
from caixa.service import Service, ServiceError
from organized_family import OrganizedFamily, build_organized

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc).isoformat()


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    family: OrganizedFamily = build_organized(tmp_path / "organized")
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    made.call("settings.set", {"values": {"documents.ocr": False, "documents.enrich": False}})
    job = made.import_start("pdf", str(family.root), {"organized": True})
    assert made.wait(job["id"], 120)["status"] == "done"
    with made._require_box().master() as master:
        sure = master.add_person("Banco Atlântico", is_owner=False)  # the same name
        master.set_category([sure], "business")
        suffix = master.add_person("Seguradora Horizonte SA")  # the same without the suffix
        close = master.add_person("Energia")  # only close to "Energia do Norte"
        master.commit()
    made._ids = {"sure": sure, "suffix": suffix, "close": close}  # type: ignore[attr-defined]
    yield made
    made.close()


def _names(service: Service, every: bool = False) -> dict[str, Any]:
    return {n["name"]: n for n in service.call("identities.names", {"every": every})["names"]}


def test_a_name_is_sure_only_when_the_same_or_the_same_without_a_suffix(service: Service) -> None:
    names = _names(service)
    assert names["Banco Atlântico"]["best"]["sure"] is True
    assert names["Seguradora Horizonte"]["best"]["sure"] is True
    assert names["Energia do Norte"]["best"]["reason"] == "close to it"
    assert names["Energia do Norte"]["best"]["sure"] is False


def test_the_count_comes_first_and_changes_nothing(service: Service) -> None:
    said = service.call("identities.match.sure", {"dry_run": True})
    assert said["count"] == 2 and said["matched"] == []
    assert _names(service)["Banco Atlântico"]["status"] == "pending"


def test_only_the_sure_ones_are_matched(service: Service) -> None:
    done = service.call("identities.match.sure", {})
    assert done["count"] == 2
    every = _names(service, every=True)
    assert every["Banco Atlântico"]["status"] == "matched"
    assert every["Banco Atlântico"]["person_id"] == service._ids["sure"]  # type: ignore[attr-defined]
    assert every["Seguradora Horizonte"]["person_id"] == service._ids["suffix"]  # type: ignore[attr-defined]
    assert every["Energia do Norte"]["status"] == "pending"  # close is never enough
    assert {n["name"] for n in done["matched"]} == {"Banco Atlântico", "Seguradora Horizonte"}


def test_what_is_matched_takes_the_identitys_category(service: Service) -> None:
    service.call("identities.match.sure", {})
    from caixa.documents.pages import draw_documents

    draw_documents(service._require_box())
    page = (service._require_box().root / "Documents/PDF/PDF.html").read_text(encoding="utf-8")
    assert 'data-identity="Banco Atlântico"' in page
    rows = [r for r in page.split("<li class=\"drow\"")[1:] if 'data-identity="Banco Atlântico"' in r]
    assert rows and all('data-category="business"' in r for r in rows)


def test_a_tab_limits_it_to_its_source(service: Service) -> None:
    with service._require_box().master() as master:
        master.connection.execute(
            "INSERT INTO found_names (name, normalized, source, created_at) "
            "VALUES ('Seguradora Horizonte Lda', 'seguradora horizonte lda', 'filename_tag', ?)", (NOW,)
        )
        master.commit()
    done = service.call("identities.match.sure", {"source": "filename_tag"})
    assert done["count"] == 1
    assert _names(service)["Seguradora Horizonte"]["source"] == "author"  # the author's name still waits


def test_a_decision_can_be_undone_one_by_one(service: Service) -> None:
    done = service.call("identities.match.sure", {})
    found = next(n["id"] for n in done["matched"] if n["name"] == "Seguradora Horizonte")
    service.call("identities.undo", {"found": found})
    assert any(n["id"] == found for n in service.call("identities.names", {})["names"])


def test_it_is_a_write_so_a_box_open_read_only_refuses(service: Service) -> None:
    assert Service.METHODS["identities.match.sure"].write
    assert ServiceError


# --- The first document of a name, to look at before matching (2026-12-03) ----------------------------


def test_a_name_carries_its_first_document(service: Service) -> None:
    names = _names(service)
    first = names["Banco Atlântico"]["first_document"]
    assert first["file_path"].endswith(".pdf") and first["file_path"].startswith("Documents/PDF/")
    assert first["title"]
    # the first is the earliest by date among the documents the name came from
    with service._require_box().master() as master:
        dates = [
            r[0] for r in master.connection.execute(
                "SELECT d.date FROM found_name_items fi JOIN found_names f ON f.id = fi.found_name_id "
                "JOIN documents d ON d.item_id = fi.item_id WHERE f.name = 'Banco Atlântico' "
                "AND d.date IS NOT NULL"
            )
        ]
    assert first["date"] == min(dates)


def test_a_name_with_no_document_has_none(service: Service) -> None:
    with service._require_box().master() as master:
        master.connection.execute(
            "INSERT INTO found_names (name, normalized, source, created_at) "
            "VALUES ('Somebody Else', 'somebody else', 'filename_tag', ?)", (NOW,)
        )
        master.commit()
    assert _names(service)["Somebody Else"]["first_document"] is None
