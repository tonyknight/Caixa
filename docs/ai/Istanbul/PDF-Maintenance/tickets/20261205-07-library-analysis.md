---
id: 20261205-07-library-analysis
title: Library analysis
type: feature
priority: medium
status: done
created: 2026-12-05
updated: 2026-12-05
closed: 2026-12-05
notes: ''
parent:
depends_on:
- 20261205-05-library-scan
- 20261205-06-the-proposal-reader
subtasks: []
plan_status: done
---
## Description

`library.analyze`: a time-boxed job that, for each leftover, inspects it, reads its text (OCR into the sidecar only), gathers evidence, optionally asks the local model, verifies quotes, and stores a proposed name `(date) Subject (Author) [Tags]` with evidence and a confidence. Applies nothing. Requirement R10.

## Acceptance criteria

- [ ] Each leftover gets a proposal with evidence (source, quote, page), a confidence by Caixa's rule, and a state `proposed`
- [ ] The library file is never changed; scans are OCR'd into the sidecar only
- [ ] The model is optional, local only, and its quotes are verified on the page they cite
- [ ] Time-boxed like R2 (`max_minutes`, `max_documents`), resumable, cancellable
- [ ] No page text in logs; `library.analyze` and `caixa library analyze` in the protocol list

## Context

Requirements R10; `enrich.read`, `verify_quote`, `ocr._read_broken`, `evidence.text_dates`, ticket 06's reader, ticket 02's time boxes.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: `caixa/library/propose.py` composes a proposal from evidence (pure, no I/O) and `caixa/library/analyze.py` is the time-boxed job that gathers it. A proposal is `(date) Subject (Author) [Tag]` where each part has a source: the **date** is the file name's (day precision over month over year); a month-precision or ambiguous name date stands as its year, unless exactly one distinct full day in the same year (or month) is written on the pages, which then completes it, quoted with its page; the model's date is used only when verified on its page and the name has none. The **author** is the name's (an identity preferred), else the model's if verified on its page and matched to an identity, else missing. **Tags** come only from the file name. The **subject** is what the name leaves, else the properties' title, else the model's title. Missing parts are listed in `missing`; a name is composed from what is known (a partial proposal), never invented. **Confidence** is Caixa's rule, not a model score: 0 when the date or the author is missing; otherwise 0.5, +0.2 when the date is a full day, +0.2 when the author is an identity of the box, +0.1 when a second source agrees with the date (page or model, verified). Evidence rows are `{part, source, quote, page}`; quotes are at most 80 characters from the page and the page text itself is never stored. Page text is read from the library file by PyMuPDF; a scan is OCR'd into the sidecar's own working folder (`work/library/ocr`) and the library file is never written. The model is optional and local only (`enrich.provider`, `enrich.read`, `verify_quote`); if none is set the analysis runs on the name and the pages alone. `Limits` (`max_minutes`, `max_documents`) box the job; workers share the reading by `in_parallel` with the sidecar written on one thread; a proposal already made for the file as it is (same size and mtime) is kept, so a run resumes.

### T01: composing a proposal
Files: `caixa/library/propose.py` (new), `tests/test_library_propose.py` (new)
Verify: `python -m pytest tests/test_library_propose.py -q`
- [ ] todo
- [x] done
### T02: the analysis job
Files: `caixa/library/analyze.py` (new), `caixa/library/store.py` (proposals: put, get, resume), `tests/test_library_analyze.py` (new)
Verify: `python -m pytest tests/test_library_analyze.py tests/test_library_scan.py -q`
- [ ] todo
- [x] done
### T03: service, command, protocol and Jobs
Files: `caixa/service.py`, `caixa/cli.py`, `tests/test_worker_protocol.py`, `web/src/client/pages/JobsPage.tsx`, `web/src/client/locales.ts`, `caixa/data/web`, `docs/Documentation/Collector.md`
Verify: `python -m pytest tests/test_library_analyze.py tests/test_worker_protocol.py -q` and `cd web && npx vitest run src/client/pages`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `caixa/library/propose.py` composes `(date) Subject (Author) [Tag]` from the kind name reading, the dates on the pages and a checked model answer, listing what is missing and scoring confidence by Caixa's own rule. `caixa/library/analyze.py` is the time-boxed job: workers (`in_parallel`, processes) examine each leftover (OCR of scans into the sidecar's folder only, the copy removed at once), compose a proposal and, with a local model set, ask it, using its answers only where their quote is found on the cited page; the sidecar is written on one thread, keeps the file's SHA-256 and resumes (a proposal made of the file as it is is kept; a changed file is read again; `--redo` reads again only what is still merely proposed). Service `library.analyze` (write) and `library.proposals` (read), commands `caixa library analyze` and `caixa library proposals`, both in the protocol list, and the Jobs page says how far a run got. Nothing is renamed, no page text is stored or logged, and a remote model is never asked.
- **Files:** `caixa/library/propose.py`, `caixa/library/analyze.py` (new), `caixa/library/store.py` (proposal stamp, `to_analyze`, `put_proposal`, `proposals`, `proposal_counts`, `set_hash`), `caixa/service.py`, `caixa/cli.py`, `tests/test_library_propose.py`, `tests/test_library_analyze.py` (new), `tests/test_worker_protocol.py`, `web/src/client/pages/JobsPage.tsx`, `web/src/client/locales.ts`, `web/tests/jobs-page.test.tsx`, `caixa/data/web`, `docs/Documentation/Collector.md`
- **Errors:** my first expectation that a receipt without a model would only lack an author was wrong (the pages alone give no date to propose, as designed); the tests were corrected, not the rule.
- **Verify:** `python -m pytest tests/test_library_propose.py tests/test_library_analyze.py tests/test_library_scan.py tests/test_worker_protocol.py -q`; `cd web && npx vitest run`; the whole suites before the ticket was closed.

## Notes

Append-only running log. Each entry dated.

### 2026-12-05
Full Python suite (2539 passed) and web suite (351 passed) green at close.
