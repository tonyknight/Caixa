---
id: 20261201-10-read-only-and-both-modes-end-to-end
title: Read-only and both modes, end to end
type: feature
priority: medium
status: done
plan_status: done
created: 2026-12-01
updated: 2026-12-02
closed: 2026-12-02
notes: ''
parent:
depends_on:
- 20261201-02-the-dashboard
- 20261201-06-the-identity-page
- 20261201-07-the-pdf-page
- 20261201-08-names-to-match-the-view
- 20261201-09-find
subtasks: []
---
## Description

Make sure the pages work in both modes (R12): from disk and served, with tools hidden when the box is
read-only, and add Playwright checks of what the gates approved, beside today's tests.

## Acceptance criteria

- [x] `box.status` says `read_only`; with `caixa serve --read-only` no tool shows on any page.
- [x] Every page opens from `file://` and served with no script error; with scripts off, links and first screens work.
- [x] Playwright checks keep what the gates approved (sizes, colours, what is hidden), added beside today's tests, none of which is changed.
- [x] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - read-only: the index served, a tile hovered (no tools)
  - read-only: an identity page served
  - scripts off: the index and an identity page

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R12. `box.status`'s `read_only` from the withdrawn ticket 20 (`caixa/box.py`) at `5f2c6f5` (the last commit with the withdrawn shell; `git show 5f2c6f5:<path>`).
`web/tests/e2e-support.ts` (`startCaixa` can take arguments, as in the withdrawn version).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

Design: Caixa never trusts the page to refuse a change (a read-only service refuses every write); the pages only stop offering tools. The server marks each box file it sends with a `caixa-mode` cookie (`read-only` or `writable`) that the page scripts read synchronously, so a page served read-only behaves, for its tools, as one opened from disk, while it still reads: the find box, the search inside an identity's texts and the documents' search and Ask keep working. The pages' scripts are not changed otherwise.

### T01: Read-only reaches the pages: box.status says it, and the served pages hide every tool
Files: `caixa/box.py` (`status` carries `read_only`), `caixa/web.py` (a `caixa-mode` cookie on every box file), `tools/chattr/src/chattr/templates/index.js`, `person.js`, `caixa/documents/templates/document-edit.js`, `document.js`, `web/tests/e2e-support.ts` (`startCaixa` takes `--box` and `--read-only`), `tests/test_web_server.py`, `tests/test_box.py` or the existing status test
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_web_server.py tests/test_box.py`
- [x] done

### T02: Read-only in a browser: the index, an identity page and the document pages show no tool, and still read and search
Files: `web/tests/e2e-readonly.test.ts` (new)
Verify: `cd web && pnpm exec vitest run tests/e2e-readonly.test.ts`
- [x] done

### T03: Every page opens from disk and served (both modes) with no script error; with scripts off links and first screens work
Files: `web/tests/e2e-pages.test.ts` (new)
Verify: `cd web && pnpm exec vitest run tests/e2e-pages.test.ts`
- [x] done

### T04: What the gates approved, kept as checks: colours, sizes, what is hidden
Files: `web/tests/e2e-approved.test.ts` (new)
Verify: `cd web && pnpm exec vitest run tests/e2e-approved.test.ts`
- [x] done

### T05: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22)
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-sort-mail.test.ts tests/e2e-clean-mail.test.ts tests/e2e-big.test.ts tests/e2e-names.test.ts tests/e2e-find.test.ts tests/e2e-readonly.test.ts tests/e2e-pages.test.ts tests/e2e-approved.test.ts`
- [x] done

## Completion report

- **Outcome:** box.status says read_only; a box opened with caixa serve --read-only shows no tool on any page (a caixa-mode cookie the page scripts read) while reading and searching still work; every page opens from disk, served and served read-only without a script error; with scripts off first screens and links work; the gates' approved details kept as checks.
- **Files:** caixa/box.py, web.py, serve.py; tools/chattr index.js, person.js; caixa/documents document.js, document-edit.js; web/tests (e2e-readonly, e2e-pages, e2e-approved, e2e-support); tests (test_web_server, test_serve, test_repository_hygiene).
- **Errors:** caixa serve lost its link line when a job was running as the box opened (a job takes over sys.stdout); fixed with its own test.
- **Verify:** Chattr 940 passed; relevant Caixa files 226 passed; browser 51 passed.
- **UI review gate:** Approved by the maintainer, 2026-12-02.

## Notes

Append-only running log. Each entry dated.

### 2026-12-02
T01-T04 built: box.status says read_only; the server marks each box file with a caixa-mode cookie that the page scripts read, so a box opened read-only shows no tool (the service refuses every change anyway) while the find box, the search inside an identity's texts and the documents' search and Ask keep working; the how-to hints on sorting, naming and selecting are hidden then. New end-to-end checks beside today's tests (none changed): e2e-readonly, e2e-pages (every page of a box with every kind of page, from disk, served and served read-only: no script error; scripts off: first screens, links reach files that exist), e2e-approved (the orange counts, the ramp, year labels, the Or/And switch, months, chip spacing, the dashboard's omitted years), and a repository check that no screenshot is tracked. Found and fixed on the way: caixa serve lost the link line when a job was running as the box opened (a job takes over sys.stdout); the box start-up in tests now stops a server that will not exit. Gate T05: https://claude.ai/artifact/QKoTgszdDRXvhUqRGNjaoT . Waiting for the maintainer's approval.

### 2026-12-02
Maintainer approved the gate (2026-12-02). Done.
