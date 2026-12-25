---
id: 20261225-02-the-photos-importer
title: "The Photos importer"
type: feature
priority: high
status: todo
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ""
parent:
depends_on:
- 20261225-01-qfoto-comes-with-caixa
subtasks: []
---

## Description

An importer beside the others: point at a folder, see what would come in, then copy it (or move it) into `Photos/`.

## Acceptance criteria

- [ ] Preview from qfoto's dry run: how many come in, are there already, are undated; first and last date.
- [ ] Copy is the default; move says what it means and removes an original only once its copy is checked.
- [ ] Progress and cancelling; an interrupted import goes on where it stopped; the Workers setting is used.
- [ ] Street maps follow as the library's setting says; without a network the import still succeeds.
- [ ] It is in Caixa's Import screen.
- [ ] Without exiftool or qfoto it says how to get them, before anything begins.

## Context

Requirements: D3, D4, D7, R1 to R3.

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
