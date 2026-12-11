---
id: 20261210-08-pdf-ocr-validation-and-local-ai-throughput
title: "PDF, OCR, validation, and local AI throughput"
type: feature
priority: medium
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on:
- 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all
subtasks: []
---

## Description

Speed up PDF import/OCR/validation, local AI enrichment, Apple Intelligence helper management, and vector top-k search (Requirement R8, Decision D3).

## Acceptance criteria

- [ ] `PdfCollector.run()` checks `source_sha256` against `master.sqlite` before OCR so re-imports skip OCR/validation on already-imported PDFs; `preview()` avoids N+1 source lookups.
- [ ] `ocr.tools()` caches `tesseract` version/language probe results per process (with a test cache-clear hook).
- [ ] `validate.py` restricts expensive pixel-diff rendering to OCR-modified pages (while still checking structure, sizes, rotation, and text retention on all pages); `library/analyze.py` skips throwaway `restore_metadata()` and pixel-diff validation; organized-only import hashes each PDF once instead of up to 4×.
- [ ] `caixa/parallel.py:in_parallel(ordered=True)` decouples pool refill from `order[0]` (`FIRST_COMPLETED`); `enrich.py:_header()` NFKD-normalizes document text once per doc and caches author knowledge across a run.
- [ ] `OpenAICompatibleTranslator` uses thread-local persistent HTTP(S) keep-alive connections; `apple_intelligence.py` enforces a read timeout and replaces failed helpers on any exception without leaking worker slots; `documents/search.py:_close()` uses `np.argpartition`.

## Context

- Requirements: R8, D3.
- Files: `caixa/collectors/pdfImport.py`, `caixa/documents/pdf/{ocr,validate}.py`, `caixa/library/analyze.py`, `caixa/documents/{importing,archive,enrich,reconcile,search}.py`, `caixa/parallel.py`, `caixa/apple_intelligence.py`, `tools/chattr/src/chattr/translation.py`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
