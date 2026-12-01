---
id: 20261201-06-the-identity-page
title: "The identity page"
type: feature
priority: medium
status: todo
created: 2026-12-01
updated: 2026-12-01
closed:
notes: ""
parent:
depends_on:
- 20261201-01-the-sidebar-regrouped
- 20261201-12-full-text-search-of-messages
subtasks: []
---

## Description

Extend Chattr's person page as the mockup's identity screen shows (R8): a left bar of filters and one
calendar replace the years bar and the stacked calendars at the top; documents join the entries.

## Acceptance criteria

- [ ] Left bar: name, kind and category; **Years**: a toggle per year with the year above a smaller count, and All; **Sources**: the same toggle and highlight, with counts, and All; **How they are linked** (counts by role); **In common** (identities and groups most shared); **Reset filters**.
- [ ] One calendar above the entries: a week-by-week row per chosen year, or every year; a week goes to its entries.
- [ ] Active filters, years and sources, as removable chips beside Reset. Years and sources combine; the address keeps the choice.
- [ ] Once any filter is set, a content search field narrows the entries further. Served, it searches inside the texts of messages, mail and documents (ticket 12's `search.text`, limited to this identity's items and the chosen years and sources); from disk it shows disabled, saying it needs Caixa.
- [ ] The calendar uses the four-step ramp `#FFE600` to `#FF8800`, grey for none (D19).
- [ ] The documents by or naming the identity are entries by date under the source PDF (Caixa's document entries, generalizing `page_links`).
- [ ] Served: rename, merge, names and handles, kind and category, beside the name; from disk, none of these show.
- [ ] With scripts off, the entries and every link work.
- [ ] Today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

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

Save them in `tickets/screenshots/<ticket-id>/`, each beside the matching mockup screen and the same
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

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**
- **UI review gate:**

## Notes

Append-only running log. Each entry dated.
