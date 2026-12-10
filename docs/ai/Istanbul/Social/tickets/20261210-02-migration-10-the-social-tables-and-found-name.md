---
id: 20261210-02-migration-10-the-social-tables-and-found-name
title: 'Migration 10: the social tables and found-name sources'
type: feature
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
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

Status: done
Current task: 

### T01: Migration 10
Files: `caixa/schema.py` (`MIGRATION_10`: `social_albums`, `social_media`, `social_posts`, `social_post_media`, `social_connections`; `found_names` and `found_name_items` rebuilt so `found_names.source` accepts `friend` and `follower`, renamed in an order that keeps every link with foreign keys on), `tests/test_social_schema.py` (new).
Notes: albums and connections carry `first_import_id` (as `items` does) so an undo can find what an import added; `platform` has no CHECK, so a later platform (Twitter/X, D18) needs no migration; `social_media` is unique per platform and SHA-256 of the export's file (the same bytes can be in both platforms' exports).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_schema.py tests/test_identities_schema.py tests/test_textsearch.py tests/test_master.py tests/test_documents_schema.py`
- [x] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
