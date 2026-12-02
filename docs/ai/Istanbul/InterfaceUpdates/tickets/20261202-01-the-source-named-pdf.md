---
id: 20261202-01-the-source-named-pdf
title: "The source named PDF"
type: feature
priority: medium
status: todo
created: 2026-12-02
updated: 2026-12-02
closed:
notes: ""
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
