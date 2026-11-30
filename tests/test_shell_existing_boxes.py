"""Existing boxes move to the shell (InterfaceUpdates, ticket 20261130-19, R14): Chattr in data mode,
the shell drawn after every job that draws pages, and the first opening after an update redrawing
a box drawn by an older Caixa."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from fixtures import family

from caixa.box import Box
from caixa.service import Service


def _whatsapp(fixture_family: Any) -> str:
    return str(fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt")


def _drawn_by(root: Path, fingerprint: str) -> None:
    path = root / ".caixa" / "box.yaml"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["pages"] = fingerprint
    path.write_text(json.dumps(data), encoding="utf-8")


def _shells(text: str) -> bool:
    return 'class="shell-nav"' in text and "/* The box's shell" in text


def _imported(tmp_path: Path, fixture_family: Any) -> Service:
    service = Service(roots=[tmp_path])
    service.box_create(str(tmp_path / "Box"), name="Box", owner=family.OWNER.name)
    done = service.wait(service.import_start("whatsapp", _whatsapp(fixture_family))["id"], 120)
    assert done["status"] == "done", done["error"]
    return service


def test_an_import_draws_the_shell(tmp_path: Path, fixture_family: Any) -> None:
    from caixa.shell.chattr_lists import path

    service = _imported(tmp_path, fixture_family)
    service.close()
    box = Box.open(tmp_path / "Box")
    index = (box.root / "index.html").read_text("utf-8")
    assert _shells(index) and 'class="dash-totals' in index
    lists = json.loads(path(box).read_text("utf-8"))
    ana = next(p for p in lists["people"] if p["title"] == "Ana Costa")
    page = (box.root / ana["path"]).read_text("utf-8")
    assert _shells(page) and "data-identity=" in page  # the shell's identity page, not Chattr's
    assert all((box.root / piece).is_file() for y in ana["years"] for piece in y["pieces"])
    from caixa.shell.draw import fingerprint

    assert box.pages == fingerprint()


def test_a_box_drawn_by_an_older_caixa_is_redrawn_as_the_shell(
    tmp_path: Path, fixture_family: Any
) -> None:
    root = tmp_path / "Box"
    _imported(tmp_path, fixture_family).close()
    _drawn_by(root, "an older Caixa")
    (root / "index.html").write_text("<html><body class='index-page'>Chattr's index</body>", "utf-8")
    (root / "notes.html").write_text("The owner's own page", "utf-8")  # never Caixa's
    service = Service(roots=[tmp_path])
    service.box_open(str(root))
    (redraw,) = [j for j in service.call("jobs.list") if j["kind"] == "refresh"]
    assert service.wait(redraw["id"], 120)["status"] == "done"
    service.close()
    assert _shells((root / "index.html").read_text("utf-8"))
    assert (root / "notes.html").read_text("utf-8") == "The owner's own page"


def test_chattrs_recorded_pages_go_and_others_stay(tmp_path: Path, fixture_family: Any) -> None:
    root = tmp_path / "Box"
    _imported(tmp_path, fixture_family).close()
    old = root / "People" / "Old Name" / "Old Name.html"
    old.parent.mkdir(parents=True)
    old.write_text("Chattr's page for someone since renamed", "utf-8")
    kept = root / "People" / "Kept" / "Kept.html"
    kept.parent.mkdir(parents=True)
    kept.write_text("Not Caixa's", "utf-8")
    record = root / ".caixa" / "pages.json"
    record.write_text(json.dumps([*json.loads(record.read_text("utf-8")), "People/Old Name/Old Name.html"]))
    service = Service(roots=[tmp_path])
    service.box_open(str(root))
    done = service.wait(service._refresh_job("pages")["id"], 120)
    assert done["status"] == "done", done["error"]
    service.close()
    assert not old.exists() and kept.read_text("utf-8") == "Not Caixa's"


def test_a_box_of_documents_alone_is_redrawn_too(tmp_path: Path, pdf_family: Any) -> None:
    root = tmp_path / "Box"
    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    shutil.copyfile(pdf_family.root / "scan_00482.pdf", pdfs / "scan_00482.pdf")
    service = Service(roots=[tmp_path])
    service.box_create(str(root), name="Box", owner=family.OWNER.name)
    service.call("settings.set", {"values": {"documents.ocr": False, "documents.enrich": False}})
    done = service.wait(service.import_start("pdf", str(pdfs))["id"], 120)
    assert done["status"] == "done", done["error"]
    service.close()
    assert _shells((root / "index.html").read_text("utf-8"))
    _drawn_by(root, "an older Caixa")
    (root / "index.html").unlink()
    service = Service(roots=[tmp_path])
    service.box_open(str(root))
    (redraw,) = [j for j in service.call("jobs.list") if j["kind"] == "refresh"]
    assert service.wait(redraw["id"], 120)["status"] == "done"
    service.close()
    assert _shells((root / "index.html").read_text("utf-8"))


def test_undo_draws_the_box_as_it_was(tmp_path: Path, fixture_family: Any) -> None:
    service = _imported(tmp_path, fixture_family)
    try:
        undone = service.wait(service.call("import.undo", {})["id"], 120)
        assert undone["status"] == "done", undone["error"]
    finally:
        service.close()
    box = Box.open(tmp_path / "Box")
    index = (box.root / "index.html").read_text("utf-8")
    assert _shells(index)
    assert not (box.root / "People" / "Ana Costa" / "Ana Costa.html").exists()


def test_a_shell_that_cannot_be_drawn_costs_only_a_warning(
    tmp_path: Path, fixture_family: Any, monkeypatch: Any
) -> None:
    import caixa.shell.draw as draw

    def broken(box: Any) -> None:
        raise OSError("the disk is full")

    monkeypatch.setattr(draw, "draw_shell", broken)
    service = Service(roots=[tmp_path])
    try:
        service.box_create(str(tmp_path / "Box"), name="Box", owner=family.OWNER.name)
        done = service.wait(service.import_start("whatsapp", _whatsapp(fixture_family))["id"], 120)
        assert done["status"] == "done", done["error"]
        assert any("pages were not redrawn" in w for w in done["result"]["warnings"])
    finally:
        service.close()
