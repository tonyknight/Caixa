---
id: 20261201-06-the-identity-page
title: The identity page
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
- 20261201-12-full-text-search-of-messages
subtasks: []
current_task: T02
plan_status: done
---
## Description

Extend Chattr's person page as the mockup's identity screen shows (R8): a left bar of filters and one
calendar replace the years bar and the stacked calendars at the top; documents join the entries.

## Acceptance criteria

- [x] Left bar: name, kind and category; **Years**: a toggle per year with the year above a smaller count, and All; **Sources**: the same toggle and highlight, with counts, and All; **How they are linked** (counts by role); **In common** (identities and groups most shared); **Reset filters**.
- [x] One calendar above the entries: a week-by-week row per chosen year, or every year; a week goes to its entries.
- [x] Active filters, years and sources, as removable chips beside Reset. Years and sources combine; the address keeps the choice.
- [x] Once any filter is set, a content search field narrows the entries further. Served, it searches inside the texts of messages, mail and documents (ticket 12's `search.text`, limited to this identity's items and the chosen years and sources); from disk it shows disabled, saying it needs Caixa.
- [x] The calendar uses the four-step ramp `#FFE600` to `#FF8800`, grey for none (D19).
- [x] The documents by or naming the identity are entries by date under the source PDF (Caixa's document entries, generalizing `page_links`).
- [x] Served: rename, merge, names and handles, kind and category, beside the name; from disk, none of these show.
- [x] With scripts off, the entries and every link work.
- [x] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## UI review gate

The ticket stops here until the maintainer approves (R16, D18). Take screenshots with Playwright
(deviceScaleFactor 2), from disk (`file://`) and served (`caixa serve`), in light and dark, of:

  - a person with many years: no filter
  - 2019 and 2020 with iMessage and PDF on, the calendar following, the chips beside Reset
  - served: a word typed in the content search
  - after Reset
  - a week clicked in the calendar
  - served: the tools beside the name
  - a business identity with documents only

Publish them as a design-review artifact (never in the repository, D22), each beside the matching mockup screen and the same
screen before the change, and send them to the maintainer. Note the approval, or the changes asked,
in Notes below. Only then mark the ticket done.

## Context

R8. Chattr: `templates/page.html` (the `years` nav and `calendars`), `pages.py` (person pages,
`page_links`). Caixa: `caixa/documents/people.py` (`person_links`). Reuse the withdrawn identity facts
(years, sources, roles, weeks, in common, groups in common) in `caixa/shell/identity_page.py` at
`5f2c6f5` (the last commit with the withdrawn shell; `git show 5f2c6f5:<path>`). Mockup: Identity in the mockups (*Caixa box pages at scale: mockups*, https://claude.ai/artifact/AkN2rAiLkv9L4RTSa2iug4).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The person page's left bar, chips, one calendar, documents as entries, search and tools
Files: `tools/chattr/src/chattr/pages.py`, `templates/page.html`, `person.js`, `caixa/web.py` (`PAGE_SCRIPTS`), `caixa/documents/people.py` (dates), `caixa/service.py` (`search.text` by name)
Verify: `cd tools/chattr && python -m pytest -q tests`
- [x] done
### T02: The tests that pin the old page, replaced with the maintainer's agreement
Files: `tools/chattr/tests/test_render_pages.py` (three), `web/tests/e2e-browse.test.ts` (one); new tests for the page
Verify: `cd tools/chattr && python -m pytest -q tests`

### T03: The gate: screenshots, then the maintainer's approval
Files: none (the screenshots are published as an artifact, D22).
Verify: `cd web && pnpm exec vitest run tests/e2e-categories.test.ts tests/e2e-people.test.ts tests/e2e-browse.test.ts tests/e2e-documents.test.ts tests/e2e-sort-mail.test.ts tests/e2e-clean-mail.test.ts`

## Completion report

- **Outcome:** The identity page: left bar, chips, one calendar by month, documents as entries, content search, served tools (Rename, Merge into…, Names and handles, Is a person/business).
- **Files:** tools/chattr page.html, person.js, pages.py; caixa/service.py (people.names), documents/people.py; tests.
- **Errors:** Merge and Names and handles were missing at the first gate; built after approval (people.names added). Five tests of the old page replaced with the maintainer's agreement: three in tools/chattr/tests/test_render_pages.py, one in tests/test_mail_pages.py, one in web/tests/e2e-browse.test.ts. tests/test_worker_protocol.py's two method lists lacked people.kind and search.text; fixed.
- **Verify:** Chattr 924 passed; Caixa relevant files 91 passed; browser 24 passed.
- **UI review gate:** Approved by the maintainer, 2026-12-01 (artifact https://claude.ai/artifact/Eo6LzceKCMn32iEeTzGQx3 and the earlier gate artifacts).

## Notes

Append-only running log. Each entry dated.

### 2026-12-01
Built (committed as in progress). FOUR tests of today's behaviour fail and need the maintainer's agreement (D18): tools/chattr/tests/test_render_pages.py test_pages_are_self_contained, test_the_lightbox_is_the_one_script_and_exactly_its_template and test_html_and_script_in_content_render_as_text pin that a person page carries only the lightbox script and the data island (2 closing script tags, no other script); the page now carries a third, person.js (in the box's script policy like the others). And web/tests/e2e-browse.test.ts 'shows a generated page with its photo and links, safely' clicks the old Years bar's link '2024'; the bar is replaced by the left bar's year toggles as the ticket asks. Everything else passes (Caixa tests, 22 of 23 browser tests). Screenshots: published as an artifact (the folder they were first kept in was removed, D22) Not done: Merge and 'names and handles' beside the name (Rename and Is a person/business are there); a business identity with documents only (a page needs messages); tools 'from disk none show' is covered, they appear only served.

### 2026-12-01
Maintainer's comments, done: the calendar is by month (twelve boxes a chosen year, the months named once beneath, each centred under its box); the chips beside Reset have room between them; the bar's counts are small, plain, orange. FIVE tests of the old page now fail and wait for the maintainer's agreement: three in tools/chattr/tests/test_render_pages.py, tests/test_mail_pages.py test_a_page_with_conversations_carries_the_overlay_script_unchanged, and web/tests/e2e-browse.test.ts 'shows a generated page with its photo and links, safely' (the first four pin that a person page carries only the lightbox, conversation and island scripts; the last clicks the old Years bar).

### 2026-12-01
Maintainer approved the gate and agreed to replacing the five old-page tests (2026-12-01). Done.
