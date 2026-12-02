---
id: 20261202-01-the-source-named-pdf
title: The source named PDF
type: feature
priority: medium
status: done
plan_status: done
created: 2026-12-02
updated: 2026-12-02
closed: 2026-12-02
notes: ''
parent:
depends_on: []
subtasks: []
---
## Description

A source is named by what it is (R17, D28): the All view's table, the Dashboard card and the chart legend
say **PDF**, as the others say WhatsApp or Mail, not "Documents". A later format will have its own
name. "Documents" stays only as the sidebar's group heading.

## Acceptance criteria

- [ ] The All view's source table row, the Dashboard's source card and the chart legend say **PDF** for the PDFs.
- [ ] The sidebar group is still "Documents", with PDF under it.
- [ ] The name is given by the program using Chattr (the source's `name`), not fixed in Chattr; a source with no name given is still called Documents.
- [ ] Nothing else on any page changes.
- [ ] Today's tests pass: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - All (the source table) and the Dashboard (card and legend), a box with messages, mail and PDFs

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen (where there is one) and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R17, D28. Chattr: `pages.py` (`_extra_source`, `_stats`, `_overview`), `templates/index.html`. Caixa: `caixa/dashboard.py` (`documents`).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

(Written after the change, which was small and started before it: the plan is for the record.)

### T01: The source's own name on the Dashboard card, the chart's legend and the table
Files: `tools/chattr/src/chattr/pages.py` (`_overview`: the name the program gives the source), `caixa/dashboard.py` (`documents` says `PDF`), `tests/test_dashboard.py` (two assertions that named the source).
Verify: `cd tools/chattr && python -m pytest -q tests && cd .. && PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_dashboard.py`
- [x] done
### T02: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22).
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts`
- [x] done

## Completion report

- **Outcome:** The source is named PDF (not Documents) in the All table, the Dashboard card and the chart's legend; the sidebar group stays Documents. The card's line counts the names found in PDFs ("PDF · 7 names"), the identity wording of round two.
- **Files:** `caixa/dashboard.py`; Chattr `pages.py` (the program using Chattr gives the source's name); `tests/test_dashboard.py`.
- **Errors:** None found; the card's line said "authors" until the identity work (tickets 02 to 04) changed the word.
- **Verify:** `tests/test_dashboard.py` and Chattr's tests pass; the browser files for categories, people, browse, documents and names pass.
- **UI review gate:** https://claude.ai/artifact/CSsCzeWjAdNJSspDqwobnc; the maintainer removed the remaining gates (2026-12-02), and the screens were then seen live on the documents page and the index in rounds 02 to 05.

## Notes

Append-only running log. Each entry dated.

### 2026-12-02
Built: the Dashboard card, the chart's legend and the All table name the source PDF (the program using Chattr gives the name; Chattr defaults to Documents); the sidebar group stays Documents. One test of today's behaviour changed, for the maintainer to confirm (D18): tests/test_dashboard.py, two assertions that named the source Documents now name it PDF (the point of the ticket). The card's line still says 'PDF · 7 authors': 'authors' goes with the identity work (tickets 02 to 04). Gate: https://claude.ai/artifact/CSsCzeWjAdNJSspDqwobnc . Waiting for the maintainer's approval.

### 2026-12-02
Closed without a separate approval: the maintainer removed the gates for the remaining tickets. The two assertions that named the source PDF (tests/test_dashboard.py) stand as agreed in the round; the card's line now says names.
