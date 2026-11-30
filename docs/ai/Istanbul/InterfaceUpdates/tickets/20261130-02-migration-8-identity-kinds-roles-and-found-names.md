---
id: 20261130-02-migration-8-identity-kinds-roles-and-found-names
title: "Migration 8: identity kinds, roles and found names"
type: feature
priority: high
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on:
- 20261130-01-the-pdfs-on-today-s-index
subtasks: []
---

## Description

The master's data model for identities: a kind on every identity, the `author` and `named`
roles on item links, and the found names an import gathers until they are matched.

## Acceptance criteria

- [ ] `people.kind` exists (`person`, `business`, `organization`), defaulting to `person`.
- [ ] `item_people.role` accepts `author` and `named`; existing rows keep their roles; documents' author links move from `sender` to `author`.
- [ ] `found_names` and `found_name_items` exist as the Requirements' Data model says.
- [ ] The migration runs on an existing box and on a new one; a box at version 8 opens with the new code only.

## Context

Requirements: Requirements: Data model (Migration 8), D3. `caixa/schema.py`, `caixa/master.py`, `caixa/documents/people.py`.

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
