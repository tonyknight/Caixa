---
id: 20261130-15-the-identity-page
title: The identity page
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: 'Identity and group pages: manifest, left bar, calendar, entries by year, address'
parent:
depends_on:
- 20261130-03-authors-as-identities
- 20261130-08-chattr-in-a-box-lists-and-entries-as-data
- 20261130-09-the-base-page-and-the-sidebar
- 20261130-14-documents-and-pdf-in-the-shell
subtasks: []
plan_status: done
---
## Description

The identity page, drawn by Caixa for every identity: the left filter bar, one calendar, and the
entries of every source merged by time.

## Acceptance criteria

- [x] Every identity, PDF-only ones included, has a page at `People/<Name>/<Name>.html`.
- [x] The left bar has the name, kind and category; years and sources as toggles with counts, each with All; links by role; identities and groups in common; Reset filters.
- [x] Years and sources combine; the calendar shows a week-by-week row per chosen year, or every year; Reset restores all; the address keeps the choice.
- [x] Entries load by year and are merged by time across sources; with scripts off, the latest year is in the HTML.

## Context

Requirements: R8, D7. `caixa/shell/`; entries from Chattr (ticket 8) and documents (ticket 14).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design (`caixa/shell/identity_page.py`, new):**

- **A section that is not in the sidebar** (`Section.hidden`) draws every identity's page,
  `People/<Name>/<Name>.html` (PDF-only identities included; never the owner), and every group's,
  `Groups/<Name>/<Name>.html`.
- **Each page's manifest** (in `data-identity`):
  - name, kind and category;
  - its years and sources with counts;
  - how it is linked, by role;
  - the identities and groups it shares the most items with;
  - a week-by-week count for each year, so the calendar shows every year without loading every
    entry;
  - each year's pieces: Chattr's (from its lists, ticket 8) and the documents'
    (`<page folder>/.data/documents-<year>-1.js`, from `caixa.documents.entries`), linked from
    the page.
- **Scripts off:** the latest year's newest 200 entries (Chattr's and the documents', by time)
  are in the page.
- **`shell.js`, `Caixa.identityPage(root)`:**
  - the left bar has year toggles and source toggles with counts, each with **All**, and
    **Reset filters**;
  - the calendar has one week-by-week row per chosen year, or every year when none is chosen; a
    click on a week goes to it;
  - entries load for the chosen years only, merge by time across sources, are filtered by
    source, and are grouped by day in a `Caixa.list`;
  - the address keeps the choice (`#years=2019,2020&sources=PDF`);
  - with no choice in the address, the latest year is chosen (a page of 48,000 entries does not
    load them all); **Reset filters** chooses every year and source.
- The page includes Chattr's lightbox and conversation scripts, so entries behave as on today's
  person pages.

### T01: The identity and group pages, their manifests and their latest entries

- Files: new `caixa/shell/identity_page.py`; `caixa/shell/sections.py` (`hidden`),
  `caixa/shell/draw.py`, `caixa/shell/builtin.py`, new `caixa/shell/templates/identity.html`; new
  `tests/test_shell_identity_page.py`.
- RED: no identity page is drawn.
- GREEN:
  - a person with messages and a document, a PDF-only business, and a group each have a page,
    and the owner has none;
  - the manifest's years, sources, roles, weeks and pieces are right, with documents' pieces
    written;
  - the newest entries are in the page;
  - the hidden section is in neither the sidebar nor the dashboard.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_identity_page.py tests/test_shell_draw.py
  tests/test_shell_sidebar.py tests/test_shell_dashboard.py`, then `python -m mypy
  --python-version 3.12 caixa`.
- [x] done
### T02: The left bar, the calendar and the entries

- Files: `caixa/shell/templates/shell.js`; `web/tests/shell-script.test.ts`.
- RED: there is no `Caixa.identityPage`.
- GREEN:
  - choosing 2019 and 2020 and PDF loads those years' pieces only, shows only PDF entries,
    merged by time, and writes `#years=2019,2020&sources=PDF`;
  - the calendar has two rows;
  - Reset chooses all;
  - opening with that address restores the choice;
  - at most 500 rows are in the page.
- Verify: `pnpm --dir web exec vitest run shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest
  -q tests/test_web_server.py tests/test_shell_identity_page.py`.
- [x] done
## Completion report

- **Outcome:**
  - **`caixa/shell/identity_page.py`:** a hidden section (`Section.hidden`, in neither the
    sidebar nor the dashboard) draws `People/<Name>/<Name>.html` for every identity but the
    owner, PDF-only identities too, and `Groups/<Name>/<Name>.html` for every group.
  - **The manifest** (`data-identity`):
    - kind, category, years and sources with counts;
    - roles;
    - the identities it shares the most items with;
    - weekly counts per year (54 weeks), so the calendar shows every year without loading
      entries;
    - each year's pieces: Chattr's from its lists, and the documents' written beside the page.
  - **Scripts off:** the latest year's newest 200 entries are in the page.
  - **`Caixa.identityPage`** (in `shell.js`):
    - year and source toggles, each with All, and Reset;
    - the address keeps the choice; with nothing in it, the latest year is chosen;
    - only the chosen years' pieces load (grouped by each piece's own key);
    - entries are merged newest first, by day, 200 to a page with Newer and Older (entries vary
      in height, so pages, not a fixed-height list);
    - the calendar has a row per chosen year, or every year;
    - Chattr's lightbox and conversation scripts are on the page.
- **Deviations:**
  - **Reset:** with nothing chosen, all is shown; the first opening chooses the latest year
    instead (an identity of 48,000 entries would otherwise load them all).
  - **Calendar clicks:** a week does not jump to its entries yet.
  - **Groups in common** are not listed yet (only identities). Both are carried to ticket 20's
    pass against real data.
- **Files:** new `caixa/shell/identity_page.py`, `caixa/shell/templates/identity.html`;
  `caixa/shell/sections.py`, `draw.py`, `builtin.py`, `templates/shell.js`, `shell-base.html`;
  new `tests/test_shell_identity_page.py` (4); `tests/test_shell_sections.py`;
  `web/tests/shell-script.test.ts` (2 new).
- **Errors:** the hidden section first shared All's nominal page, and drawing skipped it. It has
  its own path now.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_*.py
  tests/test_documents_view.py tests/test_documents_pages.py tests/test_reset.py
  tests/test_web_server.py`: all passed. `pnpm --dir web exec vitest run shell-script`: 22 passed.
  mypy: 8 errors, the baseline.
- **Review:** minors only (the three deviations above).

## Notes

Append-only running log. Each entry dated.
