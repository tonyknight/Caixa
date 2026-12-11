"""PerfPhaseA Ticket 8 tests: PDF pre-OCR dedup, OCR probe cache, validation scope, analyze,
ordered parallel refill, enrich normalization, keep-alive translation, AI timeouts, vector search.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

import pymupdf
import pytest

from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector
from caixa.documents import records
from caixa.documents.pdf import ocr



def _make_pdf(path: Path, pages: list[str], *, with_image: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for index, text in enumerate(pages):
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
        if with_image and index == 0:
            pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), 0)
            pix.clear_with(120)
            page.insert_image(pymupdf.Rect(72, 120, 140, 180), pixmap=pix)
    doc.save(path)
    doc.close()


def test_pdf_reimport_skips_ocr_and_pymupdf_on_known_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caixa import settings
    from caixa.collectors import pdfImport

    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"documents.ocr": True, "documents.enrich": False})

    src = tmp_path / "pdfs"
    _make_pdf(src / "2024-05-01 Invoice (Acme).pdf", ["Invoice 1001"])
    first = PdfCollector().run(box, src, {"workers": 1}, lambda _: None)
    assert first.inserted == 1

    # Add a second new PDF and a copy at another location, then re-import the same folder.
    _make_pdf(src / "2024-06-01 Receipt (Acme).pdf", ["Receipt 1002"])
    shutil.copyfile(src / "2024-05-01 Invoice (Acme).pdf", src / "2024-05-01 Invoice Copy.pdf")

    opened: list[str] = []
    real_open = pymupdf.open

    def tracking_open(path: Any = None, *args: Any, **kwargs: Any) -> Any:
        if path is not None:
            opened.append(Path(path).name)
        return real_open(path, *args, **kwargs)

    ocr_calls: list[str] = []
    real_ocr = pdfImport.ocr_and_validate

    def tracking_ocr(path: Path, *args: Any, **kwargs: Any) -> Any:
        ocr_calls.append(Path(path).name)
        return real_ocr(path, *args, **kwargs)

    monkeypatch.setattr(pymupdf, "open", tracking_open)
    monkeypatch.setattr(pdfImport, "ocr_and_validate", tracking_ocr)

    second = PdfCollector().run(box, src, {"workers": 1}, lambda _: None)
    assert second.inserted == 1 and second.unchanged == 2
    assert "2024-05-01 Invoice (Acme).pdf" not in opened
    assert "2024-05-01 Invoice Copy.pdf" not in opened
    assert "2024-05-01 Invoice (Acme).pdf" not in ocr_calls
    assert "2024-05-01 Invoice Copy.pdf" not in ocr_calls
    assert "2024-06-01 Receipt (Acme).pdf" in opened
    with box.master() as master:
        found = records.find_by_source(
            master, hashlib.sha256((src / "2024-05-01 Invoice (Acme).pdf").read_bytes()).hexdigest()
        )
        assert found is not None
        sources = master.connection.execute(
            "SELECT COUNT(*) FROM document_sources WHERE item_id = ?", (found,)
        ).fetchone()[0]
        assert sources == 2


def test_pdf_preview_batches_source_lookups(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    box = Box.create(tmp_path / "Box", name="Our box")
    src = tmp_path / "pdfs"
    for i in range(6):
        _make_pdf(src / f"doc_{i}.pdf", [f"Document {i}"])

    monkeypatch.setattr(
        records,
        "find_by_source",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("N+1 find_by_source called")),
    )
    preview = PdfCollector().preview(src, {"workers": 1}, box=box)
    assert preview.items == 6


def test_records_find_by_sources_handles_over_1000_hashes(tmp_path: Path) -> None:
    box = Box.create(tmp_path / "Box", name="Our box")
    with box.master() as master:
        record = records.DocumentRecord(
            format="pdf",
            original_filename="one.pdf",
            source_sha256="a" * 64,
            size=10,
            file_path="Documents/PDF/Unrecognized/one.pdf",
            archived_sha256="a" * 64,
        )
        item_id, _ = records.save_document(master, record, None)
        master.commit()
        hashes = [f"{i:064x}" for i in range(1100)] + ["a" * 64]
        found = records.find_by_sources(master, hashes)
        assert found == {"a" * 64: item_id}


def test_ocr_tools_caches_subprocess_probes_and_supports_cache_clear(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[list[str]] = []

    class FakeProc:
        def __init__(self, stdout: str) -> None:
            self.stdout = stdout
            self.stderr = ""

    def fake_run(argv: list[str], **kwargs: Any) -> FakeProc:
        calls.append(argv)
        if "--version" in argv:
            return FakeProc("tesseract 5.5.0\n")
        return FakeProc("List of available languages (1):\neng\n")

    monkeypatch.setattr(ocr.shutil, "which", lambda name: "/fake/bin/tesseract")
    monkeypatch.setattr(ocr.subprocess, "run", fake_run)
    ocr.tools.cache_clear()  # type: ignore[attr-defined]
    first = ocr.tools()
    second = ocr.tools()
    assert first == second and first.ready and first.languages == ("eng",)
    assert len(calls) == 2  # one --version, one --list-langs across two tools() calls

    ocr.tools.cache_clear()  # type: ignore[attr-defined]
    ocr.tools()
    assert len(calls) == 4  # cache_clear forced re-probe

    monkeypatch.setattr(ocr.shutil, "which", lambda name: None)
    missing = ocr.tools()
    assert not missing.ready and "tesseract" in missing.missing
    ocr.tools.cache_clear()  # type: ignore[attr-defined]


def test_validate_renders_only_ocr_pages_and_checks_all_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caixa.documents.pdf import validate as pdf_validate

    before = tmp_path / "before.pdf"
    after = tmp_path / "after.pdf"
    _make_pdf(before, ["Digital page one text", ""])
    _make_pdf(after, ["Digital page one text", "OCR page two text"])

    rendered: list[int] = []
    real_render = pdf_validate._render
    real_looks = pdf_validate._looks_the_same

    def track_render(page: Any) -> Any:
        rendered.append(page.number + 1)
        return real_render(page)

    monkeypatch.setattr(pdf_validate, "_render", track_render)
    monkeypatch.setattr(pdf_validate, "_looks_the_same", lambda a, b: real_looks(a, b))

    res = pdf_validate.validate(before, after, [2])
    assert "appearance" not in [c.name for c in res.checks if not c.passed]
    # Only page 2 (1-based) rendered on before and after -> 2 renders, never page 1
    assert rendered == [2, 2]

    # Resizing non-OCR page 1 must still fail validation!
    resized = tmp_path / "resized.pdf"
    shutil.copyfile(after, resized)
    with pymupdf.open(resized) as doc:
        doc[0].set_mediabox(pymupdf.Rect(0, 0, 500, 900))
        doc.saveIncr()
    failed = [c.name for c in pdf_validate.validate(before, resized, [2]).checks if not c.passed]
    assert "sizes" in failed


def test_library_analyze_skips_restore_metadata_and_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import ocrmypdf
    from caixa import settings
    from caixa.documents.pdf import ocr as pdf_ocr, validate as pdf_validate
    from caixa.library.analyze import analyze
    from caixa.library.scan import scan

    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"workers": 1, "documents.enrich": False})
    lib = tmp_path / "lib"
    # Blank page needs OCR when scanned
    doc = pymupdf.open()
    page = doc.new_page()
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 120, 120), 0)
    pix.clear_with(255)
    page.insert_image(pymupdf.Rect(30, 30, 300, 300), pixmap=pix)
    lib.mkdir()
    doc.save(lib / "Scan Statement.pdf")
    doc.close()
    scan(box, lib)

    monkeypatch.setattr(
        pdf_ocr,
        "tools",
        lambda: pdf_ocr.OcrTools(True, {"ocrmypdf": "1", "tesseract": "5"}, ("eng",), ()),
    )

    def fake_ocrmypdf(source: Path, output: Path, **kwargs: Any) -> Any:
        _make_pdf(output, ["Dated 2024-07-15 Statement"])
        return None

    monkeypatch.setattr(ocrmypdf, "ocr", fake_ocrmypdf)
    monkeypatch.setattr(
        pdf_ocr,
        "restore_metadata",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("restore_metadata called in analyze")),
    )
    monkeypatch.setattr(
        pdf_validate,
        "validate",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("validate called in analyze")),
    )

    result = analyze(box, lib, model=False, ocr=True)
    assert result["analyzed"] == 1 and result["ocr"] == 1
    assert not list((box.work_dir("library") / "ocr").rglob("*.pdf"))


def test_organized_only_import_avoids_duplicate_disk_hashes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caixa.collectors import pdfImport
    from caixa.documents import archive

    box = Box.create(tmp_path / "Box", name="Our box")
    src = tmp_path / "organized"
    name = "(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf"
    _make_pdf(src / name, ["Bill text"])

    examine_hashes = 0
    archive_hashes = 0
    real_examine_hash = pdfImport._hash
    real_archive_sha = archive._sha256

    def count_examine(path: Path) -> str:
        nonlocal examine_hashes
        examine_hashes += 1
        return real_examine_hash(path)

    def count_archive(path: Path) -> str:
        nonlocal archive_hashes
        archive_hashes += 1
        return real_archive_sha(path)

    monkeypatch.setattr(pdfImport, "_hash", count_examine)
    monkeypatch.setattr(archive, "_sha256", count_archive)

    result = PdfCollector().run(box, src, {"organized_only": True, "workers": 1}, lambda _: None)
    assert result.inserted == 1 and result.originals_removed == 1
    assert examine_hashes == 1
    assert archive_hashes == 0
