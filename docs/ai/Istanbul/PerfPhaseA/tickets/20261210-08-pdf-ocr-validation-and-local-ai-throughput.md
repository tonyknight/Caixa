---
id: 20261210-08-pdf-ocr-validation-and-local-ai-throughput
title: PDF, OCR, validation, and local AI throughput
type: feature
priority: medium
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Done (105+113+88+33 tests green, mypy 0 new errors)
parent:
depends_on:
- 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all
subtasks:
- id: T01
  title: PDF pre-OCR dedup, cached ocr.tools(), targeted validate.py, analyze skip,
    single-hash organized import
  status: done
- id: T02
  title: Non-blocking in_parallel(ordered=True) refill and enrich._header() NFKD &
    author knowledge cache
  status: done
- id: T03
  title: OpenAICompatibleTranslator keep-alive, AppleIntelligence timeout/slot safety,
    and np.argpartition search
  status: done
---
## Description

Speed up PDF import/OCR/validation, local AI enrichment, Apple Intelligence helper management, and vector top-k search (Requirement R8, Decision D3).

## Acceptance criteria

- [x] `PdfCollector.run()` checks `source_sha256` against `master.sqlite` before OCR so re-imports skip OCR/validation on already-imported PDFs; `preview()` avoids N+1 source lookups.
- [x] `ocr.tools()` caches `tesseract` version/language probe results per process (with a test cache-clear hook).
- [x] `validate.py` restricts expensive pixel-diff rendering to OCR-modified pages (while still checking structure, sizes, rotation, and text retention on all pages); `library/analyze.py` skips throwaway `restore_metadata()` and pixel-diff validation; organized-only import hashes each PDF once instead of up to 4×.
- [x] `caixa/parallel.py:in_parallel(ordered=True)` decouples pool refill from `order[0]` (`FIRST_COMPLETED`); `enrich.py:_header()` NFKD-normalizes document text once per doc and caches author knowledge across a run.
- [x] `OpenAICompatibleTranslator` uses thread-local persistent HTTP(S) keep-alive connections; `apple_intelligence.py` enforces a read timeout and replaces failed helpers on any exception without leaking worker slots; `documents/search.py:_close()` uses `np.argpartition`.

## Context

- Requirements: R8, D3.
- Files: `caixa/collectors/pdfImport.py`, `caixa/documents/pdf/{ocr,validate}.py`, `caixa/library/analyze.py`, `caixa/documents/{importing,archive,enrich,reconcile,search}.py`, `caixa/parallel.py`, `caixa/apple_intelligence.py`, `tools/chattr/src/chattr/translation.py`.

## Subtasks

- [x] T01: PDF pre-OCR dedup, cached `ocr.tools()`, targeted `validate.py`, `library/analyze.py`, single-hash organized import
- [x] T02: Non-blocking `in_parallel(ordered=True)` refill & `enrich._header()` NFKD + author-knowledge cache
- [x] T03: `OpenAICompatibleTranslator` keep-alive, `apple_intelligence.py` timeout/slot safety, `np.argpartition` search

## Implementation plan

Status: done
Current task: T03

### T01: PDF pre-OCR dedup, cached `ocr.tools()`, targeted `validate.py`, `library/analyze.py`, single-hash organized import
1. `caixa/documents/records.py`: Add `find_by_sources(master, sha256s)` chunked `IN` batch lookup (`{source_sha256: item_id}`).
2. `caixa/collectors/pdfImport.py`: Batch `preview()` with `find_by_sources`; in `run()`, hash candidates and query `find_by_sources` before `_examine_all(..., ocr)` so already-known PDFs skip PyMuPDF inspection & OCR/validation cleanly, while passing precomputed hashes to `_examine()` for new PDFs.
3. `caixa/documents/pdf/ocr.py`: Cache `tools()` per process (`@functools.lru_cache` with `cache_clear` hook), and add `restore_meta: bool = True` to `ocr_document()`.
4. `caixa/documents/pdf/process.py` & `caixa/library/analyze.py`: Support `restore_metadata` and `validate` flags in `ocr_and_validate()`, and disable them in `library/analyze.py` (`"validate": False, "restore_metadata": False`).
5. `caixa/documents/pdf/validate.py`: Run `_looks_the_same(_render(old), _render(new))` only when `number in ocr_pages` while keeping size/rotation, picture count, and text checks on all pages.
6. `caixa/documents/archive.py` & `caixa/documents/importing.py`: Stream-hash `source -> .part` once inside `copy_into()`, and avoid redundant re-hashing during `_remove_original()` when file `(st_dev, st_ino, st_size, st_mtime_ns)` is unchanged.

### T02: Non-blocking `in_parallel(ordered=True)` refill & `enrich._header()` NFKD + author-knowledge cache
1. `caixa/parallel.py`: Use `FIRST_COMPLETED` in `ordered=True` with bounded `ready` buffer and head-drain from `order[0]`.
2. `caixa/documents/evidence.py`, `caixa/documents/enrich.py`, `caixa/documents/reconcile.py`: Compute NFKD-folded full document text once per doc via `contains_words(plain_text, needle)` in `_header()`, and pass run-level `author_knowledge` through `_save_reading()` -> `reconcile_document()`.

### T03: `OpenAICompatibleTranslator` keep-alive, `apple_intelligence.py` timeout/slot safety, `np.argpartition` search
1. `tools/chattr/src/chattr/translation.py`: Thread-local persistent `http.client.HTTPConnection` / `HTTPSConnection` keep-alive connections with stale-socket reconnect and `close()` cleanup.
2. `caixa/apple_intelligence.py`: Enforce read timeout via `select` + unbuffered stdout reads in `_Helper.ask()`, and guard `BaseException` in `chat()` so failed/timed-out helpers never leak worker slots.
3. `caixa/documents/search.py`: Replace full `np.argsort(-scores)` in `_close()` with `np.argpartition` top-k selection (with exact fallback if needed for multi-chunk dedup).

## Completion report

- **Outcome:** All 5 Acceptance Criteria and T01–T03 subtasks completed and verified (review clean).
- **Files:** `caixa/collectors/pdfImport.py`, `caixa/documents/records.py`, `caixa/documents/pdf/{ocr,process,validate}.py`, `caixa/library/analyze.py`, `caixa/documents/{archive,importing,evidence,enrich,reconcile,search}.py`, `caixa/parallel.py`, `caixa/apple_intelligence.py`, `tools/chattr/src/chattr/translation.py`, `tests/test_perf_pdf_ai.py`, `tests/test_pdf_validate.py`, `tests/test_apple_intelligence.py`, `tools/chattr/tests/test_translation_client.py`.
- **Errors:** None (0 new mypy errors; `caixa` held at 41 pre-existing errors in 16 files; Chattr `translation.py` 0 errors).
- **Verify:** T01: 105 passed (`test_perf_pdf_ai`, `test_pdf_collector`, `test_pdf_ocr`, `test_pdf_validate`, `test_documents_named_import`, `test_library_analyze` with resolved `TMPDIR` & `CAIXA_APPLE_INTELLIGENCE=/nonexistent`); T02: 113 passed (`test_perf_pdf_ai`, `test_parallel`, `test_documents_enrich`, `test_documents_reconcile`); T03: 33 passed Chattr `test_translation_client.py` + 88 passed (`test_perf_pdf_ai`, `test_apple_intelligence`, `test_documents_search`, `test_summaries`); `mypy` clean (`41` Caixa / `0` Chattr).

## Notes

- 2026-12-10: T01 done — 105 passed across test_perf_pdf_ai, test_pdf_collector, test_pdf_ocr, test_pdf_validate, test_documents_named_import, test_library_analyze; mypy held at 41 pre-existing errors. Starting T02.
- 2026-12-10: T02 done — 113 passed across test_perf_pdf_ai, test_parallel, test_documents_enrich, test_documents_reconcile; mypy held at 41 pre-existing errors. Starting T03.
- 2026-12-10: T03 done — 33 passed Chattr test_translation_client.py, 88 passed Caixa T03 suites, 0 new mypy errors. Ticket 8 ready to close.
