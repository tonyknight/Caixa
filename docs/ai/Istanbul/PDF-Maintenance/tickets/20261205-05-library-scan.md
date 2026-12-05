---
id: 20261205-05-library-scan
title: Library scan
type: feature
priority: medium
status: done
created: 2026-12-05
updated: 2026-12-05
closed: 2026-12-05
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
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

Status: done
Current task: 

Design: the Library workbench keeps what it knows of a folder of PDFs in a sidecar SQLite file, `.caixa/work/library/library.sqlite` (the folder 0700, the file 0600; no page text, only names, sizes and times). `caixa/library/store.py` is the one place that reads and writes it (`folders`, `files`, `proposals`, `renames`; the last two are for tickets 07 and 08). `caixa/library/scan.py` walks a chosen folder (every `.pdf`, any case, in the folders inside it; not zips, not hidden or system files, no links followed; a folder inside the box is refused), classifies each file by its *name* with `organized.read_strict` (`ready`, or `leftover` with the reason), and records path, size and modification time; the SHA-256 is left until it is needed. A rescan looks only at files whose size or time changed, and at new and vanished ones (`gone`). `library.scan` is a job (kind `library-scan`); `library.status` (read-only) returns counts by status and reason and a page of files. `caixa library scan FOLDER` and `caixa library status [FOLDER] [--reason R]`. Jobs page names the new kind.

### T01: the sidecar store
Files: `caixa/library/__init__.py` (new), `caixa/library/store.py` (new), `tests/test_library_scan.py` (new)
Verify: `python -m pytest tests/test_library_scan.py -q -k store`
- [ ] todo
- [x] done
### T02: scanning and classifying, and the incremental rescan
Files: `caixa/library/scan.py` (new), `tests/test_library_scan.py`
Verify: `python -m pytest tests/test_library_scan.py -q`
- [ ] todo
- [x] done
### T03: `library.scan`, `library.status`, the commands and the Jobs label
Files: `caixa/service.py`, `caixa/cli.py`, `tests/test_worker_protocol.py`, `web/src/client/locales.ts`, `tests/test_library_scan.py`
Verify: `python -m pytest tests/test_library_scan.py tests/test_worker_protocol.py tests/test_web_server.py -q && cd web && npx vitest run tests/page.test.tsx tests/jobs-page.test.tsx`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `caixa/library/store.py` keeps, in a sidecar `.caixa/work/library/library.sqlite` (folder 0700, file 0600, never created wider, a read-only open for a read-only box), the folders scanned, their files (path, name, size, modification time, the SHA-256 once it is needed, `ready` or `leftover` with the reason) and the tables the next tickets use (`proposals`, `renames`). `caixa/library/scan.py` walks a folder (any-case `.pdf`, the folders inside it; no links, no hidden or system files, no zips, never the box, a folder inside the box refused), classifies each file by its name with `organized.read_strict`, and rescans incrementally: a file with the same size and time keeps its record, a new one is classified, a changed one is again, a vanished one is forgotten. `library.scan` (a job `library-scan`; the folder is checked first, a bad one is refused before a job is made) and `library.status` (counts by status and reason, a page of files, filters; empty before any scan, and asking makes nothing); `caixa library scan|status`. The Jobs page names the new job kinds (library scan, and the documents jobs, which had no names) and says what a scan found. The bundle was rebuilt.
- **Files:** `caixa/library/__init__.py`, `store.py`, `scan.py` (new), `caixa/box.py` (`library` is a private work folder), `caixa/service.py`, `caixa/cli.py`, `web/src/client/pages/JobsPage.tsx`, `locales.ts`, `caixa/data/web/*`, `docs/Documentation/Collector.md`, `tests/test_library_scan.py` (new), `tests/test_worker_protocol.py`, `web/tests/jobs-page.test.tsx`
- **Errors:** none unexpected; the built-window test caught that the bundle needed rebuilding after the locale change, as it should.
- **Verify:** `python -m pytest tests/test_library_scan.py tests/test_worker_protocol.py tests/test_web_server.py -q`, `cd web && npx vitest run tests/jobs-page.test.tsx tests/page.test.tsx`, `npm run build`; the whole suites before the ticket was closed

## Notes

Append-only running log. Each entry dated.

### 2026-12-05
One web test failed once in a full run (349 of 350) right after the Python suite ended, and the suite then passed twice in a row (350 of 350). The failing test was not captured, so this is an unidentified timing flake; capture the name if it happens again.
