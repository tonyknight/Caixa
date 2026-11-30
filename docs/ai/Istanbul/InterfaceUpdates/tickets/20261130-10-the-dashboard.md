---
id: 20261130-10-the-dashboard
title: The dashboard
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: 'Dashboard: totals, years by source, collection cards, identities, Needs you,
  recent'
parent:
depends_on:
- 20261130-09-the-base-page-and-the-sidebar
subtasks: []
plan_status: done
---
## Description

The dashboard: `index.html` becomes fixed-size cards that convey the box, with no per-identity
or per-item list.

## Acceptance criteria

- [x] `index.html` shows the four totals, the timeline by source, one card per section (dashed for sources not yet imported), Identities by category and kind, Needs you, and Recently added (the last five imports).
- [x] Every card has the same size whatever the counts.
- [x] `index.html` holds no per-identity or per-item list.
- [x] Needs you has buttons only when served.

## Context

Requirements: R4, D13. `caixa/shell/`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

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
- [x] done
## Completion report

- **Outcome:**
  - **`caixa/shell/dashboard.py`:**
    - totals: items, identities, size on disk, years;
    - the years by source, on one scale, from the first year to the last;
    - identities by category and by kind, never a name;
    - Needs you: names to match, identities to sort, documents to review;
    - the five newest imports.
  - **The size** leaves out the shell's own pages and data, so drawing the dashboard does not
    change it, and a second draw writes nothing.
  - **Cards:** one per collection, every one 11.5 rem high. The built-ins say what they hold
    (group conversations; conversations and accounts; documents and how many to review).
  - **Served only:** Needs you's buttons carry `data-served` and are hidden. `Caixa.reveal()`
    (in `shell.js`) shows them when Caixa is running.
- **Files:** new `caixa/shell/dashboard.py`; `caixa/shell/builtin.py`, `draw.py`,
  `templates/index.html`, `shell-base.html`, `shell.js`; new `tests/test_shell_dashboard.py`
  (7); `web/tests/shell-script.test.ts` (2 new).
- **Errors:**
  - The size first counted the shell's own pages, so each draw changed `index.html`. Caught by
    the existing "a second draw writes nothing" test.
  - A test helper expected one class per section.
  - A from-disk script test ran in jsdom's `http:` page.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_dashboard.py
  tests/test_shell_draw.py tests/test_shell_sidebar.py tests/test_shell_sections.py
  tests/test_shell_data.py tests/test_web_server.py`: 25 and 26 passed. `pnpm --dir web exec
  vitest run shell-script`: 9 passed. mypy: 8 errors, the baseline.
- **Review:** clean. Names to match links to Unrecognized until its page exists (ticket 17).
  Walking the box for its size is quick at the maintainer's scale; the full-scale budget is D14's
  later work.

## Notes

Append-only running log. Each entry dated.
