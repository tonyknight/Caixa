---
id: 20261130-04-tags-in-file-names-linked-to-identities
title: "Tags in file names linked to identities"
type: feature
priority: high
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on:
- 20261130-02-migration-8-identity-kinds-roles-and-found-names
subtasks: []
---

## Description

Tags in file names (`[Ana Costa]`) link the item to the identity they name, with the role
`named`. Tags that name no identity become found names, listed by count, usually kept as tags.

## Acceptance criteria

- [ ] A tag that matches an identity's name or alias links the item with the role `named`.
- [ ] Any other tag is a found name with the source `filename_tag`, linked to its items.
- [ ] Such tags do not count in **Needs you**.
- [ ] An identity created or renamed later picks up the items whose tags name it, at the next update.

## Context

Requirements: R9, flow 6. `caixa/documents/organized.py`, `importing.py`.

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
