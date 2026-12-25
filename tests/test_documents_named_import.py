"""An import of the owner's organized PDFs (a maintainer's request, 2026-12-04): only PDFs named with a date in
brackets, (YYYY), (YYYY-MM) or (YYYY-MM-DD), and an author in brackets after it are imported; the name is the whole truth
(date, identity, tags); no OCR and no model; each file is deleted from its folder once it is filed; the other
files stay; the import cannot be undone, for the box then holds the only copy."""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any, Iterator

import pymupdf
import pytest

from caixa.service import Service, ServiceError

GOOD = "(2024-03-12) Water bill (Águas do Vale) [Utilities] [Home].pdf"
YEAR = "(2023) Lease (Rui Pereira).pdf"
MONTH = "(2022-05) Receipt (Café Central).pdf"  # (a month is a date: ticket 20261207-04)
SKIPPED = {
    "(2021-05-10) Notes.pdf": "no author",
    "Statement 2024 (Banco Atlântico).pdf": "does not start",
    "(2024-02-30) Gas (Energia do Norte).pdf": "not a real date",
}


def _pdf(path: Path, line: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), line)
    document.save(path)
    document.close()


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    source = tmp_path / "library"
    for name in (GOOD, YEAR, MONTH, *SKIPPED):
        _pdf(source / name, f"Page of {name}")
    return source


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    yield made
    made.close()


def _run(service: Service, source: Path) -> dict[str, Any]:
    job = service.import_start("pdf", str(source), {"organized_only": True})
    done = service.wait(job["id"], 120)
    assert done["status"] == "done", done["error"]
    return dict(done["result"] or {})


def _docs(service: Service) -> dict[str, dict[str, Any]]:
    return {d["original_filename"]: d for d in service.call("documents.list", {})["documents"]}


def test_only_the_named_files_are_imported_and_deleted_the_others_stay(service: Service, folder: Path) -> None:
    result = _run(service, folder)
    assert result["inserted"] == 3 and result["originals_removed"] == 3
    assert set(_docs(service)) == {GOOD, YEAR, MONTH}
    assert not (folder / GOOD).exists() and not (folder / YEAR).exists() and not (folder / MONTH).exists()  # filed, then deleted
    for name in SKIPPED:
        assert (folder / name).is_file()  # left where they are
    told = "\n".join(result["warnings"])
    for reason in ("no author in brackets", "does not start with a date", "not a real date"):
        assert reason in told
    root = service._require_box().root
    assert (root / _docs(service)[GOOD]["file_path"]).is_file()  # (the box holds each)


def test_the_name_is_the_whole_truth_date_author_and_tags(service: Service, folder: Path) -> None:
    _run(service, folder)
    good, year = _docs(service)[GOOD], _docs(service)[YEAR]
    assert good["file_path"] == f"Documents/PDF/2024/Águas do Vale/{GOOD}"
    assert good["date"] == "2024-03-12" and good["author"] == "Águas do Vale"
    assert year["date"] == "2023" and year["author"] == "Rui Pereira"
    month = _docs(service)[MONTH]
    assert month["date"] == "2022-05" and month["date_precision"] == "month" and month["author"] == "Café Central"
    assert month["file_path"].startswith("Documents/PDF/2022/Café Central/")
    assert year["file_path"].startswith("Documents/PDF/2023/Rui Pereira/")
    with service._require_box().master() as master:
        tags = {r[0] for r in master.connection.execute("SELECT name FROM tags")}
        used = {r[0] for r in master.connection.execute("SELECT tag FROM document_tags")}
    assert tags == used == {"utilities", "home"}  # (the starter set and any other tag are gone)


def test_no_model_and_no_ocr_touch_them(service: Service, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from caixa.documents import enrich
    from caixa.documents.pdf import process

    def never(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("must not run")

    monkeypatch.setattr(process, "ocr_and_validate", never)
    monkeypatch.setattr(enrich, "read", never)
    _run(service, folder)
    with service._require_box().master() as master:
        assert master.connection.execute("SELECT COUNT(*) FROM document_runs WHERE stage IN ('ocr', 'enrich')").fetchone()[0] == 0
        assert master.connection.execute("SELECT COUNT(*) FROM document_fields WHERE source = 'ai_inference'").fetchone()[0] == 0
        assert enrich._chosen(master, None, False) == []  # (a later reading leaves them alone)
        assert enrich._chosen(master, None, True) == []


def test_a_second_run_removes_a_copy_the_box_already_holds_and_leaves_changed_files(service: Service, folder: Path, tmp_path: Path) -> None:
    _run(service, folder)
    again = tmp_path / "again"
    _pdf(again / GOOD, f"Page of {GOOD}")  # (the same bytes? no: new bytes, a different document)
    (again / GOOD).write_bytes((service._require_box().root / _docs(service)[GOOD]["file_path"]).read_bytes())
    result = _run(service, again)
    assert result["inserted"] == 0 and result["originals_removed"] == 1  # the same bytes: the box holds them
    assert not (again / GOOD).exists()
    changed = tmp_path / "changed"
    _pdf(changed / GOOD, "other content")  # the same name, other bytes: a different document
    result = _run(service, changed)
    assert result["inserted"] == 1 and result["originals_removed"] == 1


def test_a_file_inside_a_zip_is_imported_and_the_zip_is_left_whole(service: Service, folder: Path, tmp_path: Path) -> None:
    archive = tmp_path / "library.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.write(folder / GOOD, f"docs/{GOOD}")
    before = archive.read_bytes()
    job = service.import_start("pdf", str(archive), {"organized_only": True})
    done = service.wait(job["id"], 120)
    assert done["status"] == "done", done["error"]
    assert done["result"]["inserted"] == 1 and done["result"]["originals_removed"] == 0
    assert archive.read_bytes() == before


def test_such_an_import_cannot_be_undone(service: Service, folder: Path) -> None:
    _run(service, folder)
    info = service.call("import.undo.info", {})
    assert info["job"] is None and "deleted 3 original files" in info["reason"]
    with pytest.raises(ServiceError) as refused:
        service.call("import.undo", {})
    assert refused.value.kind == "conflict"
    assert len(_docs(service)) == 3  # (nothing was taken out)


def test_nor_can_one_that_was_stopped_half_way(service: Service, folder: Path) -> None:
    def heard(name: str, payload: dict[str, Any]) -> None:
        if name == "job.progress" and not all((folder / one).exists() for one in (GOOD, YEAR, MONTH)):
            service.import_cancel(payload["job"])

    service.subscribe(heard)
    job = service.import_start("pdf", str(folder), {"organized_only": True})
    assert service.wait(job["id"], 120)["status"] == "cancelled"
    assert not all((folder / one).exists() for one in (GOOD, YEAR, MONTH))  # (some are only in the box now)
    info = service.call("import.undo.info", {})
    assert info["job"] is None and "only copy" in info["reason"]
    with pytest.raises(ServiceError):
        service.call("import.undo", {})


def test_the_preview_says_what_will_happen(service: Service, folder: Path) -> None:
    told = service.import_preview("pdf", str(folder), {"organized_only": True})
    text = "\n".join(told["warnings"])
    assert told["items"] == 3
    assert "DELETED from its folder" in text and "skipped, left where they are" in text
    assert (folder / GOOD).is_file()  # (a preview writes and deletes nothing)


def test_the_ordinary_import_still_keeps_the_originals(service: Service, folder: Path) -> None:
    job = service.import_start("pdf", str(folder), {})
    done = service.wait(job["id"], 120)
    assert done["status"] == "done", done["error"]
    assert (folder / GOOD).is_file() and (folder / YEAR).is_file()
