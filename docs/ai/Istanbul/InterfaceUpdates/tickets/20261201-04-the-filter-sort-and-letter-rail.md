---
id: 20261201-04-the-filter-sort-and-letter-rail
title: The filter, sort and letter rail
type: feature
priority: medium
status: done
created: 2026-12-01
updated: 2026-12-01
closed: 2026-12-01
notes: ''
parent:
depends_on:
- 20261201-03-kinds-on-the-index
subtasks: []
current_task: T02
plan_status: done
---
## Description

Add the mockup's filter, sort and letter rail to the identity views, and give the tiles the mockup's
text hierarchy (R6).

## Acceptance criteria

- [x] A filter by name, handle or alias narrows the current view as you type.
- [x] Sort by name, most items or latest.
- [x] A letter rail on the right jumps to the first name of a letter.
- [x] Tile text: the name larger than the items-and-years line beneath it; the hover breakdown by source kept.
- [x] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - All, a filter typed (by an alias)
  - Family sorted by most items
  - the letter rail used (scrolled to M)
  - a tile close up: name and its line

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R6. Chattr: `index.html`, `index.js`. The withdrawn `Caixa.identities` (filter, sort, letters) in
`caixa/shell/templates/shell.js` at `5f2c6f5` (the last commit with the withdrawn shell; `git show 5f2c6f5:<path>`) may help. Mockup: Identities in the mockups (*Caixa box pages at scale: mockups*, https://claude.ai/artifact/AkN2rAiLkv9L4RTSa2iug4).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The filter, the sort and the letter rail on the identity views
Files: `tools/chattr/src/chattr/pages.py`, `templates/index.html`, `index.js`, `caixa/dashboard.py` (`identity_aliases`), `tests/test_render_pages.py`, `tests/test_dashboard.py`, `web/tests/e2e-categories.test.ts` (one new test)
Verify: `cd tools/chattr && python -m pytest -q tests`
- [x] done
### T02: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22).
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-sort-mail.test.ts tests/e2e-clean-mail.test.ts`

## Completion report

- **Outcome:** Filter by name, handle or alias; sort by name, most items or latest; letter rail; tile text sizes.
- **Files:** tools/chattr pages.py, index.html, index.js, tiles.css; tests.
- **Errors:** Variable-name collisions in index.js (typed, matches, bar) found and renamed.
- **Verify:** Chattr 924 passed; browser 24 passed.
- **UI review gate:** Approved by the maintainer, 2026-12-01 (artifact https://claude.ai/artifact/Eo6LzceKCMn32iEeTzGQx3 and the earlier gate artifacts).

## Notes

Append-only running log. Each entry dated.

### 2026-12-01
Built and tested (Chattr 923, Caixa 90, browser 23; none modified, one browser test added). Screenshots: published as an artifact (the folder they were first kept in was removed, D22): filter by an alias, sort by most items, the rail at M, a tile close up; served and disk. The tile's name was already larger than its items-and-years line. At the gate.

### 2026-12-01
Maintainer's comments: the buttons below the filter bar are the kind chips of ticket 03 and are now only on All and Unassigned (see ticket 03). Counts in the sidebar are small, plain and orange; white on the chosen row.

### 2026-12-01
Maintainer approved the gate and agreed to replacing the five old-page tests (2026-12-01). Done.
