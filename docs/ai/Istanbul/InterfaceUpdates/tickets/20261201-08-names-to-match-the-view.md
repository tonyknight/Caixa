---
id: 20261201-08-names-to-match-the-view
title: Names to match, the view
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
- 20261201-01-the-sidebar-regrouped
subtasks: []
current_task: T04
---
## Description

Add Names to match as a view of the index (`#names`), shown when served, as the mockup's matching
screen shows (R10). The service and CLI exist (ticket 05).

## Acceptance criteria

- [x] The mockup's table: Name found (and its items), Where, Best match (and why), Identity: **Match** as the main button and one text field; typing a few letters lists existing identities to merge into, and "Create … as a new identity". The hint "Or type a few letters of a name…" shows once, on the topmost open row; the others stay blank. No Another… button, no New identity button, no Just a tag. A decided row shows the decision and **Undo**.
- [x] Tabs by source, only for sources with names waiting; one count of the names waiting, the same in the sidebar (under Unrecognized), the tabs and Needs you.
- [x] A name that is a word is matched only by name (same name, an alias, a close spelling), never by who shares its documents; with no match it stays waiting. An identity waiting to be matched is never a tag (D19).
- [x] From disk the view and its sidebar entry do not show.
- [x] Unrecognized's own naming (drag and drop, suggestions as you type) is unchanged.
- [x] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - served: the All tab, with the hint on the top row only
  - a few letters typed, the identities listed and "Create … as a new identity"
  - a row matched, with Undo

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R10, D9. Caixa: `caixa/identities/names.py` (`_best`: limit co-occurrence to authors),
`caixa/service.py` (`identities.*`). Chattr: `index.html`, `index.js`. Mockup: Matching in the mockups (*Caixa box pages at scale: mockups*, https://claude.ai/artifact/AkN2rAiLkv9L4RTSa2iug4).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

Design: the view is built by the page's script when it is served (it asks `identities.names`, and `people.list` for the identities to merge into); from disk neither the view nor its sidebar entry nor its Needs row shows. Chattr is told only the count of names waiting (`overview["names"]`), which is the one number the sidebar, the tabs and Needs you all show; the page keeps them equal as names are decided. A name typed in the field that is not an identity's creates a new identity of that name (`identities.new` takes `name`); a person unless the name ends in a company suffix.

### T01: The service: co-occurrence only for authors; a new identity can take the name typed
Files: `caixa/identities/names.py` (`_best`, `decide_new(name=…)`), `caixa/service.py` (`identities.new` takes `name`), `tests/test_identities_names.py`, `tests/test_worker_protocol.py` if the schema list needs it
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_identities_names.py tests/test_worker_protocol.py`
- [x] done

### T02: The index: Names to match as a view (served only), its sidebar entry and Needs row
Files: `tools/chattr/src/chattr/pages.py` (`overview["names"]`, needs `served`), `templates/sidebar.html`, `templates/index.html`, `templates/index.js` (the view), `tools/chattr/tests/test_render_pages.py`
Verify: `cd tools/chattr && python -m pytest -q tests`
- [x] done

### T03: Caixa feeds it; the view end to end in a browser
Files: `caixa/dashboard.py` (`names`, `NAMES_HREF`, needs `served`), `tests/test_dashboard.py`, `web/tests/e2e-names.test.ts` (new)
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_dashboard.py && cd web && pnpm exec vitest run tests/e2e-names.test.ts`
- [x] done

### T04: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22)
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-sort-mail.test.ts tests/e2e-clean-mail.test.ts`
- [x] done

## Completion report

- **Outcome:** Names to match as a view of the index, served only: sidebar entry under Unrecognized, Needs row, tabs by source, table with Match and one field, decided rows with Undo, one count kept equal everywhere.
- **Files:** caixa/identities/names.py, service.py (identities.new name), dashboard.py; tools/chattr pages.py, sidebar.html, index.html, index.js; document.js; tests (test_identities_names, test_dashboard, test_render_pages, e2e-names).
- **Errors:** A .cell class clash with the tiles' cells; tab counts lagged the sidebar after a decision; both fixed.
- **Verify:** Chattr 933 passed; relevant Caixa files 155 passed; browser 34 passed.
- **UI review gate:** Approved by the maintainer, 2026-12-02.

## Notes

Append-only running log. Each entry dated.

### 2026-12-01
T01-T03 built: Names to match is a view of the index shown only when served (sidebar entry under Unrecognized, Needs row, section), built by the page's script from identities.names and people.list; one count kept equal in the sidebar, tabs, Needs you and footer; a name typed that is not an identity's makes a new identity of that name (a business when it ends in a company suffix, else a person); a word is matched by name alone (co-occurrence now for a document's author only). Gate T04: screenshots published as an artifact (https://claude.ai/artifact/J5fkwz9mbAyniHhSRG9AHy). Waiting for the maintainer's approval. Handles are not yet among the found names (only authors and file name tags are), so the Handles tab appears when an import records them.

### 2026-12-02
Maintainer approved the gate (2026-12-02). Done.
