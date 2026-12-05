---
id: 20261205-08-review-and-rename-in-place
title: Review and rename in place
type: feature
priority: medium
status: done
created: 2026-12-05
updated: 2026-12-05
closed: 2026-12-05
notes: ''
parent:
depends_on:
- 20261205-07-library-analysis
subtasks: []
plan_status: done
---
## Description

Review and rename in place: a review table in the tab (current name, editable proposal, evidence, confidence; Accept, Edit, Skip, Accept all confident), the PDF opened over the page through a read-only route, `library.rename` and `library.undo`. Requirements R11, R12.

## Acceptance criteria

- [ ] `library.rename` renames in place: same folder only, never overwrites (` (2)`), refuses a changed hash, records old and new names
- [ ] `library.undo` renames back while the file still has the new name and the recorded hash
- [ ] A file outside the scanned folder, or not in the sidecar, is refused
- [ ] The file route serves only files the sidecar lists under the scanned folder, same-origin; anything else is 404
- [ ] The review table works in the browser (Playwright) with the synthetic leftovers; read-only shows no rename buttons

## Context

Requirements R11, R12; `caixa/web.py` (box file serving, `_from_elsewhere`), `document.js` overlay, the Maintenance tab (ticket 04).

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: `caixa/library/rename.py` holds the decisions and the renames. `decide(box, file_ids, state, name)` sets a proposal `accepted` (its name), `edited` (a name a person typed; it is checked as a file name: no separators, not hidden, not empty, at most 200 bytes) or `skipped`; `accept_confident(box, folder, minimum)` accepts every `proposed` one with no missing part and at least that confidence. `rename(box, file_ids)` renames each accepted or edited file in place: the file must still be in the sidecar, under its scanned folder, with the recorded size and time and the recorded SHA-256 (a file never hashed, or whose hash differs, is refused); the new name is the proposal plus the file's own extension, in the same folder, and never overwrites: a name taken gets ` (2)`, ` (3)`…, made with a hard link and then an unlink so a file that appears meanwhile is never replaced. The sidecar then follows the file (new path and name, status reclassified by `read_strict`), the proposal is dropped and a `renames` row keeps old path, new path, hash and time. `undo(box, rename_id)` renames back only when the file still has the new name and the recorded hash and nothing is at the old name; the file is a leftover again and can be analysed again. Renaming is a job (`library-rename`: hashing a big library takes time) with a result of `renamed` and the `refused` with why; undo is immediate. Methods: `library.decide`, `library.rename` (job), `library.undo`, `library.renames` (read), `library.file` (read: what the route serves). The route `GET /library/<id>` serves a PDF only when the sidecar lists that file, under a scanned folder, and the file is still there, through the same same-site checks and ranged reading as the box's files; every other id or path is 404. The Maintenance tab gets a Library card: scan, analyse with limits, counts, and a review table (current name, a name box holding the proposal, confidence, evidence in a disclosure with quote and page, **Open**, **Accept**, **Save edit**, **Skip**, **Accept all confident**, **Rename accepted**, **Undo last**); read-only shows no button that changes anything.

### T01: decisions, rename and undo
Files: `caixa/library/rename.py` (new), `caixa/library/store.py` (decide, rename records, `renames`), `tests/test_library_rename.py` (new)
Verify: `python -m pytest tests/test_library_rename.py -q`
- [ ] todo
- [x] done
### T02: service, commands, protocol and the file route
Files: `caixa/service.py`, `caixa/cli.py`, `caixa/web.py`, `tests/test_library_rename.py`, `tests/test_web_server.py`, `tests/test_worker_protocol.py`
Verify: `python -m pytest tests/test_library_rename.py tests/test_web_server.py tests/test_worker_protocol.py -q`
- [ ] todo
- [x] done
### T03: the Library card and its review table
Files: `web/src/client/pages/LibraryCard.tsx` (new), `web/src/client/pages/MaintenancePage.tsx`, `web/src/client/api.ts`, `web/src/client/locales.ts`, `web/src/client/pages/JobsPage.tsx`, `web/tests/library-card.test.tsx` (new), `caixa/data/web`
Verify: `cd web && npx vitest run tests/library-card.test.tsx tests/maintenance-page.test.tsx tests/jobs-page.test.tsx`
- [ ] todo
- [x] done
### T04: Playwright in the browser, documentation
Files: `web/tests/e2e-library.test.ts` (new), `docs/Documentation/Collector.md`
Verify: `cd web && npx vitest run tests/e2e-library.test.ts`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `caixa/library/rename.py`: `decide` (accept, edit with a typed name checked as a file name, skip, put back), `accept_confident`, `rename` (in place, same folder, only a file still as it was read: not a link, under the scanned folder, size, time and SHA-256 as recorded; a taken name gets ` (2)`…, made by hard link then unlink so a file that appears meanwhile is never replaced), `undo` (while the file has the new name and the recorded hash and nothing is at the old name) and `listed_file`. Service methods `library.decide`, `library.accept`, `library.rename` (a job), `library.undo`, `library.renames`, `library.file`, each with a `caixa library` command and in the protocol list; `GET /library/<id>` serves a PDF only while the sidecar lists it under the scanned folder, through the same same-site checks and ranges as the box's files (anything else is 404). The Maintenance tab's Library card scans, proposes names (time-boxed), shows the review table with evidence, opens a PDF over the page, accepts, edits, skips, accepts all confident, renames the accepted and undoes the last rename; a box open read-only shows the review and nothing that changes anything. The Jobs page says what a rename job did.
- **Files:** `caixa/library/rename.py` (new), `caixa/service.py`, `caixa/cli.py`, `caixa/web.py`, `tests/test_library_rename.py` (new), `tests/test_web_server.py`, `tests/test_worker_protocol.py`, `web/src/client/pages/LibraryCard.tsx` (new), `MaintenancePage.tsx`, `JobsPage.tsx`, `locales.ts`, `caixa.module.css`, `web/tests/library-card.test.tsx`, `web/tests/e2e-library.test.ts` (new), `web/tests/jobs-page.test.tsx`, `caixa/data/web`, `docs/Documentation/Collector.md`
- **Errors:** the browser test found a real race: a review read again after one row's action threw away a name typed in another row, so *Save edit* silently became *Accept*. The card now keeps a typed name through a reload unless it is the stored one (a unit test first failed without the fix). My CLI test also skipped a file whose proposal a rename had already dropped; the test, not the rule, was corrected.
- **Verify:** `python -m pytest tests/test_library_rename.py tests/test_web_server.py tests/test_worker_protocol.py -q`; `cd web && npx vitest run tests/library-card.test.tsx tests/jobs-page.test.tsx tests/e2e-library.test.ts`; the whole suites before the ticket was closed.

## Notes

Append-only running log. Each entry dated.

### 2026-12-05
Full Python suite (2571 passed) and web suite (364 passed, including the Playwright library tests) green at close.
