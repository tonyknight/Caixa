"""Merging identities that have documents (a maintainer's report, 2026-12-03): their documents take the
identity they were merged into, are filed under its name, and the PDF page names that identity."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator

import pytest

from caixa.service import Service, ServiceError
from organized_family import OrganizedFamily, build_organized

PDF = "Documents/PDF"


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    family: OrganizedFamily = build_organized(tmp_path / "organized")
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    made.call("settings.set", {"values": {"documents.ocr": False, "documents.enrich": False}})
    job = made.import_start("pdf", str(family.root), {"organized": True})
    assert made.wait(job["id"], 120)["status"] == "done"
    with made._require_box().master() as master:  # what the first import did: an identity per author
        for name in ("Banco Atlântico", "Seguradora Horizonte", "Águas do Vale"):
            person = master.add_person(name)
            master.connection.execute("UPDATE authors SET person_id = ? WHERE name = ?", (person, name))
            master.connection.execute(
                "UPDATE found_names SET status = 'matched', person_id = ? WHERE name = ?", (person, name)
            )
        master.commit()
    yield made
    made.close()


def _rows(service: Service) -> list[str]:
    page = (service._require_box().root / PDF / "PDF.html").read_text(encoding="utf-8")
    return re.findall(r'<li class="drow"[^>]*data-identity="([^"]*)"', page)


def test_the_documents_of_a_merged_identity_take_the_identity_they_joined(service: Service) -> None:
    ids = {p["name"]: p["id"] for p in service.call("people.list", {})["people"]}
    service.call("people.join", {"target": ids["Seguradora Horizonte"], "people": ["Banco Atlântico", "Águas do Vale"], "handles": []})
    box = service._require_box()
    with box.master() as master:
        authors = {str(n): p for n, p in master.connection.execute("SELECT name, person_id FROM authors WHERE person_id IS NOT NULL")}
    assert set(authors) == {"Seguradora Horizonte"}  # their authors became the identity's: one name
    assert not (box.root / PDF / "2024" / "Banco Atlântico").exists()  # filed under the identity now
    assert (box.root / PDF / "2024" / "Seguradora Horizonte").is_dir()
    from caixa.documents.pages import draw_documents

    draw_documents(box)
    names = set(_rows(service))
    assert "Banco Atlântico" not in names and "Águas do Vale" not in names
    assert "Seguradora Horizonte" in names


def test_a_row_names_the_identity_even_when_its_author_has_another_name(service: Service) -> None:
    box = service._require_box()
    with box.master() as master:
        person = master.add_person("Grupo Atlântico")
        master.connection.execute("UPDATE authors SET person_id = ? WHERE name = 'Banco Atlântico'", (person,))
        master.commit()
    from caixa.documents.pages import draw_documents

    draw_documents(box)
    assert "Grupo Atlântico" in _rows(service)  # the identity, not the author's own name
    assert "Banco Atlântico" not in _rows(service)


def test_a_person_already_merged_is_told_how_to_go_on(service: Service) -> None:
    ids = {p["name"]: p["id"] for p in service.call("people.list", {})["people"]}
    service.call("people.join", {"target": ids["Seguradora Horizonte"], "people": ["Banco Atlântico"], "handles": []})
    with pytest.raises(ServiceError) as error:
        service.call("people.join", {"target": ids["Seguradora Horizonte"], "people": ["Banco Atlântico"], "handles": []})
    assert "Update the pages" in str(error.value) and "Banco Atlântico" in str(error.value)


def _merged_the_old_way(service: Service) -> None:
    """A box merged before the fix: the authors point at the identity but keep their own names."""
    box = service._require_box()
    with box.master() as master:
        keep = master.connection.execute("SELECT id FROM people WHERE name = 'Seguradora Horizonte'").fetchone()[0]
        master.connection.execute("UPDATE authors SET person_id = ? WHERE name IN ('Banco Atlântico', 'Águas do Vale')", (keep,))
        master.connection.execute("DELETE FROM people WHERE name IN ('Banco Atlântico', 'Águas do Vale')")
        master.commit()


def test_a_box_merged_before_the_fix_is_refiled_by_one_command(service: Service) -> None:
    _merged_the_old_way(service)
    box = service._require_box()
    assert (box.root / PDF / "2024" / "Banco Atlântico").is_dir()
    said = service.call("identities.refile", {"dry_run": True})
    assert said["authors"] == 2 and (box.root / PDF / "2024" / "Banco Atlântico").is_dir()  # nothing changed
    done = service.call("identities.refile", {})
    assert done["authors"] == 2
    assert not (box.root / PDF / "2024" / "Banco Atlântico").exists()
    assert (box.root / PDF / "2024" / "Seguradora Horizonte").is_dir()
    assert set(_rows(service)) >= {"Seguradora Horizonte"} and "Banco Atlântico" not in _rows(service)
    assert service.call("identities.refile", {})["authors"] == 0  # nothing left to do


def test_the_command_says_how_many_and_asks_first(service: Service, capsys: pytest.CaptureFixture[str]) -> None:
    from caixa import cli

    _merged_the_old_way(service)
    root = str(service._require_box().root)
    service.close()
    assert cli.main(["identities", "refile", "--dry-run", "--box", root]) == 0
    assert "2 authors" in capsys.readouterr().out
