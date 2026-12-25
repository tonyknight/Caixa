---
id: 20261225-05-the-gallery-in-caixa-s-window
title: "The gallery in Caixa's window"
type: feature
priority: high
status: todo
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ""
parent:
depends_on:
- 20261225-02-the-photos-importer
subtasks: []
---

## Description

Caixa's server serves the gallery at the box's own address, with a policy of its own, and passes changes of albums to qfoto.

## Acceptance criteria

- [ ] The gallery opens and works at Caixa's address: photos, map, search, detail view; nothing is refused by the policy.
- [ ] Scripts are let in from `Photos/.qfoto/gallery/` only, and only for the gallery's page; the policy of every other page is unchanged.
- [ ] Albums and smart albums can be made and changed, through a call qfoto promises, with Caixa's own checks of who asks.
- [ ] Read-only: the gallery shows everything and changes nothing.

## Context

Requirements: D18, D19, R10, R11.

## Subtasks

Written with the implementation plan, when the ticket is reached.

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
