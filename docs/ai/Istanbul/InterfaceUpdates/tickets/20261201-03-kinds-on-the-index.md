---
id: 20261201-03-kinds-on-the-index
title: Kinds on the index
type: feature
priority: medium
status: done
created: 2026-12-01
updated: 2026-12-01
closed: 2026-12-01
notes: ''
parent:
depends_on:
- 20261201-01-the-sidebar-regrouped
subtasks: []
current_task: T02
plan_status: done
---
## Description

Show identities' kinds on the index (R6, D3): Caixa passes each identity's kind to Chattr with its
category; a business's face is square; kind chips filter the view; and, served,
the selected identities' kind can be set among the actions that appear with a selection.

## Acceptance criteria

- [x] Kinds reach Chattr from the master (like `categories`); Chattr on its own treats everyone as a person.
- [x] Square faces for businesses; each tile keeps its own colour.
- [x] Kind chips: People and Businesses, only for kinds the box holds, shown on All and Unassigned (the maintainer's change: not inside categories, no "All kinds"); pressing an active chip clears it.
- [x] Served: with a selection, **Kind** sets person or business (`people.kind`; a stored `organization` value shows as business, D19), and the change waits for Update the pages as other changes do.
- [x] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - All with people and businesses mixed
  - Businesses chip on, within Business
  - served: two tiles selected, the selection's actions with Kind

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R6, D3. Add back the service method `people.kind` from the withdrawn ticket 12
(`caixa/service.py`, test in `tests/test_shell_identities.py`) at `5f2c6f5` (the last commit with the withdrawn shell; `git show 5f2c6f5:<path>`). Chattr: `index.html`
tiles, `index.js` (selection and the footer's actions). Mockup: Identities in the mockups (*Caixa box pages at scale: mockups*, https://claude.ai/artifact/AkN2rAiLkv9L4RTSa2iug4).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: Kinds reach the index; square faces; kind chips; Kind buttons when served
Files: `tools/chattr/src/chattr/pages.py`, `templates/index.html`, `index.js`, `tiles.css`, `caixa/dashboard.py`, `caixa/service.py` (`people.kind`), `tests/test_render_pages.py`, `tests/test_dashboard.py`, `tests/test_service_people.py`
Verify: `cd tools/chattr && python -m pytest -q tests`
- [x] done
### T02: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22).
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-sort-mail.test.ts tests/e2e-clean-mail.test.ts`

## Completion report

- **Outcome:** Kinds reach the index (square faces for businesses; People and Businesses chips on All and Unassigned only; Kind buttons when served).
- **Files:** tools/chattr pages.py, index.html, index.js, tiles.css; caixa/dashboard.py, service.py (people.kind); tests.
- **Errors:** The maintainer asked for the chips to go from category views and for 'All kinds' to go (2026-12-01); done.
- **Verify:** Chattr 924 passed; Caixa relevant files 91 passed; browser 24 passed.
- **UI review gate:** Approved by the maintainer, 2026-12-01 (artifact https://claude.ai/artifact/Eo6LzceKCMn32iEeTzGQx3 and the earlier gate artifacts).

## Notes

Append-only running log. Each entry dated.

### 2026-12-01
Built and tested (Chattr 922, Caixa 82, browser 22, none modified). Screenshots: published as an artifact (the folder they were first kept in was removed, D22). Waiting at the UI gate. The tile's data-kind is last among its attributes because e2e-categories matches data-category and data-items side by side.

### 2026-12-01
Maintainer's comments, done: the kind chips were a mistake in the category views (the mockup had them only on All identities), where People or Businesses contradicted the category. Now: only on All and Unassigned, two chips (People, Businesses), no 'All kinds': pressing a chip again lets everyone back; counts small, orange, plain.

### 2026-12-01
Maintainer approved the gate and agreed to replacing the five old-page tests (2026-12-01). Done.
