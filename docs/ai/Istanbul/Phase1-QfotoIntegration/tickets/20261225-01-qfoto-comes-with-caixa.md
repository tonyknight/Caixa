---
id: 20261225-01-qfoto-comes-with-caixa
title: "qfoto comes with Caixa"
type: feature
priority: high
status: todo
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

Installing Caixa installs qfoto. A box knows its `Photos/` folder and says in its README what it is. Diagnostics and the import know whether exiftool is there.

## Acceptance criteria

- [ ] `tools/install.sh` and `pyproject.toml` install qfoto with Caixa, and a test holds them to it.
- [ ] A new box's README describes `Photos/`; a box made before gets it with its first photo import.
- [ ] Without exiftool the photo import says how to get it, before anything begins; diagnostics list it for photos.

## Context

Requirements: D1, R1, R12.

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
