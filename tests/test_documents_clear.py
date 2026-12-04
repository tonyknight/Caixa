"""Taking every PDF out of the box (a maintainer's request, 2026-12-04): files, pages, records, tags and the
identities nobody touched that were made for them, with the UI drawn again; what is not a PDF's stays."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from organized_family import build_organized

from caixa.service import Service, ServiceError


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    family = build_organized(tmp_path / "organized")
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    made.call("settings.set", {"values": {"documents.ocr": False, "documents.enrich": False}})
    job = made.import_start("pdf", str(family.root), {"organized": True})
    assert made.wait(job["id"], 120)["status"] == "done"
    yield made
    made.close()


def _counts(service: Service) -> dict[str, int]:
    with service._require_box().master() as master:
        db = master.connection
        return {
            table: int(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in ("documents", "document_pages", "document_fields", "document_tags", "tags", "authors", "chunks")
        } | {"items": int(db.execute("SELECT COUNT(*) FROM items WHERE type = 'document'").fetchone()[0])}


def test_every_pdf_goes_from_the_box_the_database_and_the_pages(service: Service) -> None:
    box = service._require_box()
    assert (box.root / "Documents" / "PDF" / "PDF.html").is_file() and _counts(service)["documents"] > 0
    done = service.call("documents.clear", {})
    assert done["documents"] > 0 and done["files"] >= done["documents"] and done["left"] == []
    assert not (box.root / "Documents").exists()  # (files, the page, the folders)
    assert not any((box.root / ".data").glob("documents-*.js")) if (box.root / ".data").exists() else True
    assert all(count == 0 for count in _counts(service).values())  # (documents, pages, facts, tags, authors)
    assert service.call("documents.list", {})["documents"] == []
    assert service.call("import.undo.info", {})["job"] is None  # (an undo could bring them back)


def test_an_identity_that_was_sorted_stays_and_one_nobody_touched_goes(service: Service) -> None:
    item = service.call("documents.list", {})["documents"][0]["item_id"]
    service.call("documents.update", {"item_id": item, "author": "Banco Aurora"})
    other = service.call("documents.list", {})["documents"][1]["item_id"]
    service.call("documents.update", {"item_id": other, "author": "Padaria Estrela"})
    with service._require_box().master() as master:
        master.set_category([master.person_id("Banco Aurora")], "business")
        master.commit()
    done = service.call("documents.clear", {})
    assert done["identities"] >= 1
    with service._require_box().master() as master:
        names = [p.name for p in master.people()]
    assert "Banco Aurora" in names and "Padaria Estrela" not in names and "Maria Costa" in names


def test_a_file_someone_else_put_in_documents_is_left_and_told(service: Service) -> None:
    box = service._require_box()
    mine = box.root / "Documents" / "PDF" / "notes.txt"
    mine.write_text("mine", encoding="utf-8")
    done = service.call("documents.clear", {})
    assert done["left"] == ["Documents/PDF/notes.txt"] and mine.is_file()


def test_it_waits_for_a_running_import(service: Service, tmp_path: Path) -> None:
    job = service.import_start("pdf", str(tmp_path / "organized"), {})
    try:
        service.call("documents.clear", {})
    except ServiceError as error:
        assert error.kind == "busy"
    finally:
        service.wait(job["id"], 120)


def test_the_index_and_its_sidebar_are_drawn_again_in_a_box_with_messages(tmp_path: Path, fixture_family: object) -> None:
    """A maintainer's report (2026-12-04): after `caixa documents clear` the PDF entry stayed in the sidebar
    and led nowhere. The CLI's service has no worker to run a queued redraw, so it is drawn at once."""
    from fixtures import family

    family_pdfs = build_organized(tmp_path / "organized")
    made = Service(roots=[tmp_path])
    try:
        made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
        made.call("settings.set", {"values": {"documents.ocr": False, "documents.enrich": False}})
        chat = str(fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt")  # type: ignore[attr-defined]
        assert made.wait(made.import_start("whatsapp", chat)["id"], 120)["status"] == "done"
        assert made.wait(made.import_start("pdf", str(family_pdfs.root), {"organized": True})["id"], 120)["status"] == "done"
        index = tmp_path / "Box" / "index.html"
        assert "Documents/PDF/PDF.html" in index.read_text(encoding="utf-8")  # (the sidebar leads to the PDF page)
        made.call("documents.clear", {})
        assert not (tmp_path / "Box" / "Documents").exists()
        assert "Documents/PDF/PDF.html" not in index.read_text(encoding="utf-8")
        assert made._require_box().pending()["changes"] == 0
        again = made.call("documents.clear", {})  # (run again on a box already cleared: it draws what is stale)
        assert again["documents"] == 0
    finally:
        made.close()
