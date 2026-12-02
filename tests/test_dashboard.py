"""The Dashboard's numbers Caixa adds (InterfaceUpdates R4, D21): documents are a source like the
others, and nothing shows for what the box does not hold. Synthetic family only."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

from caixa import dashboard, settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.collectors.registry import discover


def _box_with_pdf(tmp_path: Path, pdf_family: Any) -> Box:
    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"documents.ocr": False, "documents.enrich": False})
    source = tmp_path / "pdfs"
    source.mkdir()
    shutil.copyfile(pdf_family.root / "scan_00482.pdf", source / "scan_00482.pdf")
    PdfCollector().run(box, source, {"workers": 1}, lambda step: None)
    return box


def test_an_empty_box_adds_nothing(tmp_path: Path) -> None:
    box = Box.create(tmp_path / "Box", name="Our box")
    assert dashboard.documents(box) is None
    assert dashboard.recent(box) == []
    assert dashboard.kinds(box) == ""
    assert dashboard.needs(box)[0]["count"] == 0
    assert dashboard.overview(box)["names"] == {"count": 0}


def test_names_waiting_are_one_number_and_a_view_only_caixa_follows(
    tmp_path: Path, pdf_family: Any
) -> None:
    box = _box_with_pdf(tmp_path, pdf_family)
    with box.master() as master:
        master.connection.execute(
            "INSERT INTO found_names (name, normalized, source, created_at) VALUES "
            "('Banco', 'banco', 'author', 'now'), ('Ana', 'ana', 'handle', 'now')"
        )
        master.connection.execute(
            "UPDATE found_names SET status = 'tag' WHERE name = 'Ana'"
        )  # (decided: not waiting)
        master.commit()
    found = dashboard.overview(box)
    assert found["names"] == {"count": 1}
    (row,) = [n for n in found["needs"] if n["label"] == "Names to match"]
    assert (row["count"], row["href"], row["served"]) == (1, "#names", True)


def test_documents_are_counted_as_a_source(tmp_path: Path, pdf_family: Any) -> None:
    box = _box_with_pdf(tmp_path, pdf_family)
    found = dashboard.documents(box)
    assert found is not None
    assert found["items"] == 1 and found["files"] == 1 and found["bytes"] > 0
    assert found["line"].startswith("PDF")
    recent = dashboard.recent(box)
    assert recent and recent[0]["added"] == "1 added" and recent[0]["name"]


def test_the_index_dashboard_carries_the_documents(
    tmp_path: Path, pdf_family: Any, fixture_family: Any
) -> None:
    """Messages and documents in one box: a card, and a row in the All view's table."""
    box = _box_with_pdf(tmp_path, pdf_family)
    chat = fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    discover().get("whatsapp").run(box, chat, {}, lambda step: None)
    index = (box.root / "index.html").read_text(encoding="utf-8")
    overview = index[index.index('<section class="overview"') :]
    overview = overview[: overview.index("</section>")]
    assert re.search(r'class="k">Documents</span><b>1</b>', overview)
    # (an undated document has no place on the timeline yet: Chattr's own test draws its colour)
    assert "Recently added" in overview and "Needs you" in overview
    table = index[index.index('<table class="sources"') : index.index("</table>")]
    assert ">Documents</span></td>" in table


def test_document_pages_carry_the_index_sidebar(
    tmp_path: Path, pdf_family: Any, fixture_family: Any
) -> None:
    """With Chattr's index there, the PDF page and the author pages carry its sidebar, every link
    made to land from the page's own folder, the PDF entry marked as the page they are on."""
    box = _box_with_pdf(tmp_path, pdf_family)
    chat = fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    discover().get("whatsapp").run(box, chat, {}, lambda step: None)
    assert (box.root / ".caixa" / "sidebar.html").is_file()
    page = (box.root / "Documents" / "PDF" / "PDF.html").read_text(encoding="utf-8")
    assert 'class="sidebar"' in page and 'href="../../index.html#family"' in page
    assert 'class="out current" href="../../Documents/PDF/PDF.html"' in page
    assert "Collections › Documents › PDF" in page
    author = next(
        p for p in (box.root / "Documents" / "PDF").rglob("*.html") if p.name != "PDF.html"
    )
    depth = len(author.relative_to(box.root).parts) - 1
    text = author.read_text(encoding="utf-8")
    assert 'class="sidebar"' in text and f'href="{"../" * depth}index.html#family"' in text


def test_identities_that_are_not_people_are_told_to_the_index(tmp_path: Path) -> None:
    box = Box.create(tmp_path / "Box", name="Our box")
    with box.master() as master:
        bank = master.add_person("Banco Atlântico")
        master.add_person("Ana Costa")
        master.connection.execute("UPDATE people SET kind = 'business' WHERE id = ?", (bank,))
        master.commit()
    assert dashboard.identity_kinds(box) == {"Banco Atlântico": "business"}
    assert dashboard.overview(box)["identity_kinds"] == {"Banco Atlântico": "business"}


def test_the_other_names_of_an_identity_are_told_to_the_index(tmp_path: Path) -> None:
    box = Box.create(tmp_path / "Box", name="Our box")
    with box.master() as master:
        ana = master.add_person("Ana Costa")
        master.add_alias(ana, "ana@example.com", "email")
        master.add_alias(ana, "+351 912 345 678", "phone")
        master.commit()
    assert dashboard.identity_aliases(box) == {"Ana Costa": ["ana@example.com", "+351 912 345 678"]}


def test_the_find_box_looks_for_documents_by_title_and_tag(tmp_path: Path, pdf_family: Any) -> None:
    box = _box_with_pdf(tmp_path, pdf_family)
    with box.master() as master:
        item = master.connection.execute("SELECT item_id FROM documents").fetchone()[0]
        master.connection.execute(
            "INSERT INTO document_tags (item_id, tag) VALUES (?, 'Travel'), (?, 'Ana Costa')",
            (item, item),
        )
        master.add_person("Ana Costa")  # a tag that names an identity has its own row there instead
        master.commit()
    rows = dashboard.find(box)
    (document,) = [r for r in rows if r["k"] == "document"]
    assert (
        document["n"] and document["h"].startswith("Documents/PDF/") and document["a"] == ["Travel"]
    )
    assert [(r["n"], r["h"], r["s"]) for r in rows if r["k"] == "tag"] == [
        ("Travel", "Documents/PDF/PDF.html", "1 document")
    ]
    assert dashboard.overview(box)["find"] == rows
    empty = Box.create(tmp_path / "Empty", name="Empty")
    assert dashboard.find(empty) == []
