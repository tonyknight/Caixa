---
id: 20261210-02-migration-10-the-social-tables-and-found-name
title: 'Migration 10: the social tables and found-name sources'
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: 'Migration 10: social tables; friend and follower found names'
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Migration 10 (R5, data model): the social tables, and the `friend` and `follower` sources of found
names (the table rebuilt to change its CHECK).

## Acceptance criteria

- [x] `social_albums`, `social_media`, `social_posts`, `social_post_media`, `social_connections` exist as the Requirements' data model says, with their keys and indexes.
- [x] `found_names.source` accepts `friend` and `follower`; existing found names and their items survive the rebuild.
- [x] A box at version 9 (with messages, mail, documents and found names) migrates when opened; the migration test checks rows before and after.
- [x] `items.type` values `post`, `photo`, `video` are accepted wherever types are checked.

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

- **Outcome:** Migration 10 adds `social_albums`, `social_media`, `social_posts`, `social_post_media` and `social_connections`, and lets found names come from `friend` and `follower`. Posts, pictures and videos are ordinary items, so a caption is found by the full-text search that messages already have (tested). A version-9 master keeps every found name and link when Caixa opens it.
- **Files:** `caixa/schema.py` (`MIGRATION_10`), `tests/test_social_schema.py` (new, 5 tests).
- **Errors:** Rebuilding `found_names` naively would have cascade-deleted `found_name_items` with foreign keys on; the migration fills new tables, drops the old child then parent, and renames (the rename rewrites the new child's reference). The test's first comparison failed only because Caixa's connection returns `sqlite3.Row`.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_social_schema.py tests/test_identities_schema.py tests/test_textsearch.py tests/test_master.py tests/test_documents_schema.py`: 42 passed. mypy: 41 errors, the same as before the change (this container's baseline; the earlier projects' "8" was another mypy setup).

## Review

2026-12-10, in session. **Verdict: clean.** Matches the Requirements' data model, with three additions stated in the plan (`first_import_id` on albums and connections for undo; no CHECK on `platform`, for a later platform; pictures unique per platform). Red then green; the migration is tested both from a raw version-9 database with foreign keys on and through `apply_migrations`.

## Notes

Append-only running log. Each entry dated.
