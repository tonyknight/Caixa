---
id: 20261130-02-migration-8-identity-kinds-roles-and-found-names
title: 'Migration 8: identity kinds, roles and found names'
type: feature
priority: high
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on:
- 20261130-01-the-pdfs-on-today-s-index
subtasks: []
plan_status: in-progress
current_task: T02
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

Status: in-progress
Current task: T02

**Design:**

- `MIGRATION_8` in `caixa/schema.py`:
  - `ALTER TABLE people ADD COLUMN kind TEXT NOT NULL DEFAULT 'person' CHECK (kind IN ('person',
    'business', 'organization'))`;
  - `item_people` rebuilt (SQLite cannot change a CHECK) with the roles `sender`, `recipient`,
    `participant`, `depicted`, `mentioned`, `author`, `named`. A document's `sender` row becomes
    `author`, and other rows keep their role. The index `item_people_by_person` is made again;
  - `found_names`:
    - columns: `id`, `name`, `normalized`, `source`, `status`, `person_id`, `created_at`,
      `decided_at`;
    - `source`: `author`, `filename_tag`, `photo_tag`, `video_tag` or `handle`;
    - `status`: `pending`, `matched` or `tag`;
    - `person_id` references `people`, `ON DELETE SET NULL`;
    - unique on `(source, normalized)`;
  - `found_name_items (found_name_id, item_id, role)`, with cascades from both sides and an
    index by item.
- `caixa/master.py`:
  - `Person` gains `kind`;
  - `delete_items` removes the items' `found_name_items`;
  - `merge_people` moves the source's found names to the target;
  - `delete_person` puts the person's matched found names back to `pending`.
- `caixa/documents/people.py`: a document's author is linked as `author` (was `sender`);
  `ROLES = ("author", "mentioned")`; the person-page note says "by them" for `author`.

### T01: Migration 8

- Files: `caixa/schema.py`, `tests/test_identities_schema.py` (new).
- RED: a new master has no `people.kind` or `found_names`; a version 7 master with a document's
  `sender` link and a message's `sender` link is not migrated.
- GREEN: the migration. A new master is at version 8. A migrated master keeps every link, with
  the document's link now `author` and the message's still `sender`. The CHECKs accept `author`
  and `named`, and refuse an unknown role and kind. `found_names` refuses a second
  `(source, normalized)`.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_schema.py
  tests/test_documents_schema.py tests/test_master.py`, then `python -m mypy --python-version
  3.12 caixa`.
- [x] done
### T02: The new roles and found names in use

- Files: `caixa/master.py`, `caixa/documents/people.py`, `tests/test_identities_schema.py`, the
  tests of document people (`tests/test_documents_people.py`).
- RED: a document's author is still linked as `sender`; deleting an item leaves its found-name
  rows; merging two people leaves the found names on the one removed.
- GREEN: as in the design.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_schema.py
  tests/test_documents_people.py tests/test_master.py tests/test_service_people.py`, then mypy.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
