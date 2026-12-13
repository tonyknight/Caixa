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


def test_in_parallel_ordered_refills_workers_while_head_is_blocked() -> None:
    import threading
    import time
    from concurrent.futures import Future

    from caixa.parallel import in_parallel

    gate = threading.Event()
    started: list[int] = []
    saved: list[int] = []
    lock = threading.Lock()

    def ask(item: int) -> int:
        with lock:
            started.append(item)
        if item == 0:
            assert gate.wait(timeout=3.0), "item 0 timed out waiting for worker refill"
        else:
            time.sleep(0.01)
            with lock:
                if 2 in started:
                    gate.set()
        return item

    def save(item: int, future: "Future[int]") -> None:
        saved.append(future.result())

    in_parallel(range(4), ask, save, workers=2, ordered=True)
    assert saved == [0, 1, 2, 3]
    assert 2 in started  # item 2 started while item 0 was still blocked on worker 0


def test_enrich_header_normalizes_document_text_once_and_caches_author_knowledge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caixa import settings
    from caixa.documents import author_knowledge, enrich, evidence

    doc = enrich.DocumentInput(
        filename="statement.pdf",
        properties={},
        pages=[(1, "Statement from Banco Atlântico"), (2, "Page two text")],
        page_count=2,
        authors=[f"Author {i}" for i in range(25)] + ["Banco Atlântico"],
        accepted=["Accepted One", "Banco Atlântico"],
    )

    body_find_calls = 0
    real_find = evidence._find

    def counting_find(*args: Any, **kwargs: Any) -> Any:
        nonlocal body_find_calls
        if args and "Statement from Banco Atlântico" in str(args[0]):
            body_find_calls += 1
        return real_find(*args, **kwargs)

    monkeypatch.setattr(evidence, "_find", counting_find)
    text_plain_calls = 0
    real_plain = evidence._plain

    def counting_plain(text: str) -> str:
        nonlocal text_plain_calls
        if "Statement from Banco Atlântico" in text:
            text_plain_calls += 1
        return real_plain(text)

    monkeypatch.setattr(evidence, "_plain", counting_plain)
    header1 = enrich._header(doc, "all of them")
    header2 = enrich._header(doc, "second look")
    assert "Banco Atlântico" in header1 and "Banco Atlântico" in header2
    assert body_find_calls == 0
    assert text_plain_calls == 1

    # Also verify author_knowledge.load is called once per enrich_documents() run across multiple docs
    box = Box.create(tmp_path / "Box", name="Our box")
    settings.save(box, {"documents.enrich": False})
    with box.master() as master:
        for i in range(3):
            rec = records.DocumentRecord(
                format="pdf",
                original_filename=f"doc{i}.pdf",
                source_sha256=f"{i + 1:064x}",
                size=10,
                file_path=f"Documents/PDF/Unrecognized/doc{i}.pdf",
                archived_sha256=f"{i + 1:064x}",
                pages=1,
            )
            item_id, _ = records.save_document(master, rec, None)
            records.set_pages(master, item_id, [records.PageText(1, "Body text", "pdf", "text", 1.0)])
        master.commit()

    loads = 0
    real_load = author_knowledge.load

    def counting_load(b: object) -> Any:
        nonlocal loads
        loads += 1
        return real_load(b)

    monkeypatch.setattr(author_knowledge, "load", counting_load)

    class FakeClient:
        model = "fake"

        def chat(self, messages: Any, **kwargs: Any) -> tuple[str, dict[str, Any]]:
            return (
                '{"type":"bill","category":"financial","title":"Bill","author":{"name":null,"evidence":null,"page":null},'
                '"date":{"value":null,"kind":"issue","evidence":null,"page":null},"other_dates":[],"tags":[],'
                '"summary":"One bill.","filename_conflicts":[]}',
                {},
            )

    settings.save(box, {"documents.enrich": True, "workers": 1})
    monkeypatch.setattr(
        enrich,
        "provider",
        lambda values, reading=True: (FakeClient(), {"provider": "endpoint", "model": "fake", "budget": 4000}),
    )
    res = enrich.enrich_documents(box)
    assert res["done"] == 3
    assert loads == 1


def test_vector_search_close_uses_argpartition_and_deduplicates_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import numpy as np
    from caixa.documents import search as doc_search

    box = Box.create(tmp_path / "Box", name="Our box")
    with box.master() as master:
        for doc_idx in range(12):
            rec = records.DocumentRecord(
                format="pdf",
                original_filename=f"doc{doc_idx}.pdf",
                source_sha256=f"{doc_idx + 10:064x}",
                size=10,
                file_path=f"Documents/PDF/Unrecognized/doc{doc_idx}.pdf",
                archived_sha256=f"{doc_idx + 10:064x}",
                pages=2,
            )
            item_id, _ = records.save_document(master, rec, None)
            records.set_pages(master, item_id, [records.PageText(1, f"text {doc_idx}", "pdf", "text", 1.0)])
            for chunk_idx in range(4):
                # Give doc 9 highest score, doc 3 second highest, etc.
                angle = 0.05 * doc_idx + 0.002 * chunk_idx
                if doc_idx == 9:
                    vec = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
                elif doc_idx == 3:
                    vec = np.array([0.95, 0.31225, 0.0, 0.0], dtype=np.float32)
                else:
                    vec = np.array([max(0.3, 0.85 - angle * 0.5), 0.5, 0.1, 0.0], dtype=np.float32)
                vec = vec / np.linalg.norm(vec)
                master.connection.execute(
                    "INSERT INTO chunks (item_id, page, start, end, text, embedding, embedding_model) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        item_id,
                        1,
                        chunk_idx * 10,
                        (chunk_idx + 1) * 10,
                        f"passage {doc_idx}-{chunk_idx}",
                        vec.tobytes(),
                        "test-model",
                    ),
                )
        master.commit()

    calls = 0
    real_argpartition = np.argpartition

    def tracking_argpartition(*args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        return real_argpartition(*args, **kwargs)

    monkeypatch.setattr(np, "argpartition", tracking_argpartition)
    with box.master(read_only=True) as master:
        hits = doc_search._close(master, [1.0, 0.0, 0.0, 0.0], "test-model", [], [], most=3)
    assert len(hits) == 3
    assert hits[0]["original_filename"] == "doc9.pdf"
    assert hits[1]["original_filename"] == "doc3.pdf"
    assert calls >= 1

