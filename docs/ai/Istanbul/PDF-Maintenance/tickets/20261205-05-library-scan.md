---
id: 20261205-05-library-scan
title: "Library scan"
type: feature
priority: medium
status: todo
created: 2026-12-05
updated: 2026-12-05
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

The Library workbench's first piece: scan a folder of PDFs, classify each as `ready` for the organized import or by the reason it is not, keep the result in a sidecar store, and rescan incrementally. Requirements R8, D1.

## Acceptance criteria

- [ ] `caixa/library/store.py`: `.caixa/work/library/library.sqlite`, owner-only, with files, proposals and renames tables
- [ ] `library.scan(folder)` is a job: finds PDFs with `PdfCollector.locate`, classifies with `organized.read_strict`, records path, size, mtime (SHA-256 lazily)
- [ ] A rescan reads only what changed (size or mtime), and forgets files that are gone
- [ ] `library.status` returns counts by reason and a page of files; `caixa library scan|status` commands
- [ ] No page text in logs; method names in the protocol list

## Context

Requirements R8, D1; `caixa/collectors/pdfImport.py::_named`, `organized.read_strict`, `Service._enqueue`.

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
