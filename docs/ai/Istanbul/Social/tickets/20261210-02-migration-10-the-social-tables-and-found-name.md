---
id: 20261210-02-migration-10-the-social-tables-and-found-name
title: "Migration 10: the social tables and found-name sources"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

Migration 10 (R5, data model): the social tables, and the `friend` and `follower` sources of found
names (the table rebuilt to change its CHECK).

## Acceptance criteria

- [ ] `social_albums`, `social_media`, `social_posts`, `social_post_media`, `social_connections` exist as the Requirements' data model says, with their keys and indexes.
- [ ] `found_names.source` accepts `friend` and `follower`; existing found names and their items survive the rebuild.
- [ ] A box at version 9 (with messages, mail, documents and found names) migrates when opened; the migration test checks rows before and after.
- [ ] `items.type` values `post`, `photo`, `video` are accepted wherever types are checked.

## Context

R5, D4. `caixa/schema.py` (migrations 1–9, `MIGRATIONS`), `caixa/master.py`, `tests/test_master.py`, the migration tests of earlier projects.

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
