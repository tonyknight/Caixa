---
id: 20261229-03-purposes-the-database-and-settings
title: "Purposes, the database and settings"
type: feature
priority: high
status: todo
created: 2026-12-29
updated: 2026-12-29
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

Vaults and their two purposes, the tables, the settings, and the two documents: the Schema and the Rules.

## Acceptance criteria

- [ ] A vault says what it is for in `.qvideo/purpose.yaml`; `entertainment` and `home` come with qvideo.
- [ ] The database has versions that only go forward, and one qvideo at a time uses a vault.
- [ ] The Schema and the Rules are in `tools/qvideo/docs/`, and a test holds them to the code.
- [ ] Nothing is written into a folder that another program keeps, without being asked.

## Context

Requirements: D6 to D8; the data model; R7.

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
