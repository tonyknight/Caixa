---
id: 20261210-09-the-dashboards
title: "The dashboards"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: [20261210-08-the-left-bar-s-social-section]
subtasks: []
---

## Description

The dashboards (R8, D15): a card and a timeline colour for each platform on the box's Dashboard
(Chattr's overview takes more than one extra source), and each platform's own dashboard page.

## Acceptance criteria

- [ ] The box's Dashboard shows a Facebook and an Instagram card (count, short line, sparkline, identities tagged most) and their colours in the timeline; the PDF card is unchanged; no card for a platform not imported.
- [ ] `Social/Facebook/Facebook.html` and `Social/Instagram/Instagram.html`: totals, posts across the years, albums with covers, people tagged most, friends or followers matched and waiting; the left bar beside them.
- [ ] Each page opens from disk and served without a script error; screenshots looked at (R14).

## Context

R8, D15. `tools/chattr/src/chattr/pages.py` (`_overview`, `_extra_source`), `caixa/dashboard.py`, `caixa/documents/view.py` and its templates (a Caixa page with the left bar), `caixa/web.py` (`PAGE_SCRIPTS`).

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

## Notes

Append-only running log. Each entry dated.
