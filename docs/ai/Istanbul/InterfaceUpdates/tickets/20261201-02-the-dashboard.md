---
id: 20261201-02-the-dashboard
title: The dashboard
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
plan_status: done
---
## Description

The index opens on a **Dashboard** view, as the mockup's Main screen shows (R4), in place of today's
numbers above All. Caixa computes the numbers from the master and passes them to Chattr; Chattr on
its own shows its own numbers in the same layout (R13).

## Acceptance criteria

- [ ] Four totals: items, identities, size on disk, years. Documents count as items, and their files as files.
- [ ] Documents (PDF) appear as a source wherever sources do, when the box holds PDFs: its own card, its colour in the timeline, and a row in the All view's source table (items, files, size, first and last date) beside Mail and the messaging sources; the totals include them.
- [ ] One timeline across the years, by source, on one scale.
- [ ] One card per collection the box holds, all the same size whatever they hold (count, a short line, a sparkline, the identities with the most items). No card for a source not imported.
- [ ] Identities by category and kind (person, business): counts only, never names.
- [ ] Needs you: names to match and identities to sort, each a link; their buttons only when served.
- [ ] Recently added: the last five imports that added something (D13).
- [ ] All, the categories and the other views are unchanged.
- [ ] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - the Dashboard, a box with messages, mail and PDFs
  - the Dashboard, a box with only PDFs (no empty cards)
  - served: Needs you with its buttons

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R4, D13, D17. Reuse the numbers of the withdrawn `caixa/shell/dashboard.py` (totals, years by source,
identities by category and kind, needs, recent) from `5f2c6f5` (the last commit with the withdrawn shell; `git show 5f2c6f5:<path>`). Chattr: `index.html`
(`<section class="dashboard">`), `pages.py` (`stats`). Mockup: Main in the mockups (*Caixa box pages at scale: mockups*, https://claude.ai/artifact/AkN2rAiLkv9L4RTSa2iug4).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: Chattr draws the Dashboard view
Files: `tools/chattr/src/chattr/pages.py` (`_overview`, `_extra_source`, `_stats(extra)`, `overview` through `render_index`, `render_pages`, `_index`), `commands.py` (`publish`, `publish_index`), `templates/index.html`, `templates/index.js`, `tests/test_render_pages.py`.
Verify: `cd tools/chattr && python -m pytest -q tests`
- [x] done
### T02: Caixa gives it the documents, the names to match, the last imports and the kinds
Files: `caixa/dashboard.py`, `caixa/collectors/chattr.py` (both `publish` and `publish_index` calls), `tests/test_dashboard.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_dashboard.py tests/test_documents_view.py tests/test_mail_index.py`
- [x] done
### T03: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22).
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-sort-mail.test.ts tests/e2e-clean-mail.test.ts`
- [x] done
## Completion report

- **Outcome:** The index opens on a Dashboard view: four totals, one "Across the years" timeline by source (years with 10 items or fewer left out, counted under the chart), one card per source the box holds, identities by category with colour circles, Needs you and Recently added. Documents (PDF) are a source like the others: a card, a colour in the timeline, a row in All's source table and a part of the totals. All keeps its numbers and table, with the Mail card saying "N accounts" in one line. The sidebar's PDF link, which the sidebar script swallowed, opens its page.
- **Files:** Chattr: `pages.py` (`_overview`, `_extra_source`, `_stats`), `commands.py`, `templates/index.html`, `index.js`, `page.html`, `mail.html`, `conversation.html` (back links to `#all`), `tests/test_render_pages.py`. Caixa: `caixa/dashboard.py`, `caixa/collectors/chattr.py`, `tests/test_dashboard.py`, `tests/test_mail_pages.py`. Browser tests: `web/tests/e2e-categories.test.ts`, `e2e-browse.test.ts`.
- **Errors:** none open. Tests changed with the maintainer's agreement (2026-12-01): the index opens on the Dashboard, so seven browser tests click All first; the "← All people" links go to `index.html#all` (one Chattr string); the mail card line (one assertion). New tests: the Dashboard, documents as a source, the timeline filter, the sidebar link not swallowed.
- **Verify:** Chattr 921 passed; Caixa dashboard, mail-pages and documents-view 28 passed; browser tests (categories, people, browse, documents, sort-mail, clean-mail) 22 passed.
- **UI review gate:** approved by the maintainer on 2026-12-01 (see Notes).

## Notes

Append-only running log. Each entry dated.

### 2026-12-01
T01-T02 built and tested (Chattr 919, Caixa dashboard/documents-view/mail-index 37, e2e 21, none modified). Screenshots: published as an artifact (the folder they were first kept in was removed, D22) Waiting at the UI gate. Open for the maintainer: (1) the index still opens on All, because opening on the Dashboard changes what e2e-categories expects at load; (2) All keeps its numbers and source table (now with a PDF row); (3) a box with only PDFs still has the small index, not Chattr's.

### 2026-12-01
Maintainer: 'The dashboard looks good', with two changes, both made: dropped the 'Most:' line under the source cards (it overflowed on small screens); added a colour circle beside each category in the Identities card, matching the bar. Re-shot. Waiting for explicit approval and for answers to the three open points (default view, All's numbers, PDF-only box).

### 2026-12-01
Maintainer's answers 2026-12-01: (1) the index opens on the Dashboard; the e2e tests that expected All at load now click All first (e2e-categories x4, e2e-browse x2), and the '← All people' links go to index.html#all (one Chattr test string and one tests/test_mail_pages.py assertion updated, with agreement). (2) All keeps its numbers and table; the Mail card is one line, 'N accounts', not one line per account. (3) PDF link: clicking it did nothing because the sidebar script took any click for a view change (the page element also carries data-view) — a bug from ticket 20261124-17, fixed, with a new e2e test that fails without the fix. The redesigned PDF page is ticket 07, not built yet.

### 2026-12-01
Maintainer: years with 10 items or fewer are left out of 'Across the years' so the real data is contiguous. Done: a year needs more than 10 items (MIN_YEAR_ITEMS in chattr/pages.py); the count of years left out is under the chart; with 12 bars or fewer each bar has its year under it; a box where every year is small draws them all rather than an empty chart. Screenshot: after-timeline-sparse-years-light.png. The new PDF view is ticket 07, not built.

### 2026-12-01
UI review gate approved by the maintainer: 'Yes, let's close it and move on.'
