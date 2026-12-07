"""The documents' page is drawn again when it was drawn by an older Caixa (a maintainer's report, 2026-12-04:
changes to the PDF page's markup and style never reached a box, because only Chattr's templates were counted
when deciding whether the pages were old, and a box of PDFs alone has no messages to redraw)."""

from __future__ import annotations

import json
from pathlib import Path

from chattr.pages import EXTRA_TEMPLATES, templates_fingerprint
from organized_family import build_organized

from caixa.box import Box
from caixa.documents.pages import TEMPLATES
from caixa.service import Service


def test_the_documents_templates_are_part_of_what_draws_the_pages() -> None:
    assert TEMPLATES in EXTRA_TEMPLATES
    before = templates_fingerprint()
    EXTRA_TEMPLATES.remove(TEMPLATES)
    try:
        assert templates_fingerprint() != before  # (the fingerprint rests on them)
    finally:
        EXTRA_TEMPLATES.append(TEMPLATES)


def test_a_box_of_pdfs_drawn_by_an_older_caixa_is_drawn_again_when_opened(tmp_path: Path) -> None:
    family = build_organized(tmp_path / "organized")
    service = Service(roots=[tmp_path])
    service.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    service.call("settings.set", {"values": {"documents.ocr": False, "documents.enrich": False}})
    job = service.import_start("pdf", str(family.root), {"organized": True})
    assert service.wait(job["id"], 120)["status"] == "done"
    service.close()
    root = tmp_path / "Box"
    page = root / "Documents" / "PDF" / "PDF.html"
    assert "view-switch" in page.read_text(encoding="utf-8")
    page.write_text("<html>drawn by an older Caixa</html>", encoding="utf-8")
    settings = root / ".caixa" / "box.yaml"
    data = json.loads(settings.read_text(encoding="utf-8"))
    data["pages"] = "an older drawing"
    settings.write_text(json.dumps(data), encoding="utf-8")

    reopened = Service(roots=[tmp_path])
    reopened.box_open(str(root))
    reopened.close()
    assert "view-switch" in page.read_text(encoding="utf-8")
    assert Box.open(root).pages == templates_fingerprint()
