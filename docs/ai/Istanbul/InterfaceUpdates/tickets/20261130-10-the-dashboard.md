---
id: 20261130-10-the-dashboard
title: The dashboard
type: feature
priority: medium
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on:
- 20261130-09-the-base-page-and-the-sidebar
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

The dashboard: `index.html` becomes fixed-size cards that convey the box, with no per-identity
or per-item list.

## Acceptance criteria

- [ ] `index.html` shows the four totals, the timeline by source, one card per section (dashed for sources not yet imported), Identities by category and kind, Needs you, and Recently added (the last five imports).
- [ ] Every card has the same size whatever the counts.
- [ ] `index.html` holds no per-identity or per-item list.
- [ ] Needs you has buttons only when served.

## Context

Requirements: R4, D13. `caixa/shell/`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

**Design (`caixa/shell/dashboard.py`, new; `templates/index.html`):**

- **Totals:**
  - items (`items`);
  - identities (All's count);
  - size on disk (the files above `.caixa/`, walked once per draw);
  - years (the span).
- **Across the years:** one bar per year from the first to the last, stacked by source:
  Messages (items from messages that are not mail), Mail (`service = 'Mail'`) and Documents (type
  `document`). The bars share one height scale, and the chart has a fixed height.
- **Source cards:** one per top-level section of Collections (planned ones dashed), each the same
  size. The built-ins' cards say what they hold: "N group conversations", "N conversations · M
  accounts", "N documents · R to review".
- **Identities:** the counts by category (Family, Friends, Business, Acquaintances, Unassigned,
  Unrecognized), and by kind (people, businesses, organizations). No names.
- **Needs you**, each row a link:
  - names to match (authors waiting), and handles no one is named for (Unrecognized);
  - identities to sort (Unassigned);
  - documents to review.

  Each row has a button marked `data-served`, hidden from disk; `shell.js` shows them when
  served.
- **Recently added:** the last five imports (`imports`, newest first): date, the collector's
  name, and how many were added.
- `index.html` holds no per-identity or per-item list.

### T01: The dashboard's content

- Files: new `caixa/shell/dashboard.py`; `caixa/shell/builtin.py` (cards), `caixa/shell/draw.py`,
  `caixa/shell/templates/index.html`, `shell-base.html`; new `tests/test_shell_dashboard.py`.
- RED: the dashboard has none of these.
- GREEN: a box with messages, mail and documents over three years, people of each kind,
  imports and a document to review shows:
  - the totals;
  - three years of bars with each source;
  - the Collections cards, every one with the same fixed height;
  - the identities by category and kind;
  - the Needs you rows;
  - the five newest imports;
  - no identity's name.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_dashboard.py tests/test_shell_draw.py
  tests/test_shell_sidebar.py`, then `python -m mypy --python-version 3.12 caixa`.
- [x] done
### T02: Needs you's buttons, served only

- Files: `caixa/shell/templates/shell.js`; `web/tests/shell-script.test.ts`.
- RED: `[data-served]` buttons stay hidden when served.
- GREEN: served, they are shown; from disk they stay hidden.
- Verify: `pnpm --dir web exec vitest run shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest
  -q tests/test_web_server.py`.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
