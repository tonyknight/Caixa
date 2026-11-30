---
id: 20261130-04-tags-in-file-names-linked-to-identities
title: Tags in file names linked to identities
type: feature
priority: high
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: Tags naming identities link as named; other tags wait as found names
parent:
depends_on:
- 20261130-02-migration-8-identity-kinds-roles-and-found-names
subtasks: []
plan_status: done
---
## Description

Tags in file names (`[Ana Costa]`) link the item to the identity they name, with the role
`named`. Tags that name no identity become found names, listed by count, usually kept as tags.

## Acceptance criteria

- [x] A tag that matches an identity's name or alias links the item with the role `named`.
- [x] Any other tag is a found name with the source `filename_tag`, linked to its items.
- [x] Such tags do not count in **Needs you**.
- [x] An identity created or renamed later picks up the items whose tags name it, at the next update.

## Context

Requirements: R9, flow 6. `caixa/documents/organized.py`, `importing.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design (`caixa/identities/tags.py`, new):**

- **`sync_tags(master) -> {item_id: {person_id}}`** runs in `link_documents`, after
  `sync_authors`. For every document with an organized name (its `organized` field, read by
  `read_organized`), each tag `[…]`:
  - names an identity (by name or alias, as `people.match`), or a found name `filename_tag`
    that was matched: the document is linked to that identity with the role `named` (never the
    owner). A pending found name for it becomes `matched`;
  - is a found name kept as a tag (`tag`): nothing;
  - otherwise: a pending found name `filename_tag`, with the document in `found_name_items` (role
    `named`).
- **`link_documents`** keeps `named` links up to date with `author` and `mentioned`
  (`ROLES = ("author", "mentioned", "named")`). Since it runs before every draw, an identity
  created or renamed later picks up the documents whose tags name it at the next update.
- **Needs you:** only `author` found names count. That is ticket 10's to show; here it is
  recorded in the module text.

### T01: Tags in file names link to identities

- Files: new `caixa/identities/tags.py`; `caixa/documents/people.py`; new
  `tests/test_identities_tags.py`.
- RED: an organized PDF named `… [Ana Costa] [Travel].pdf`, in a box where Ana Costa is an
  identity, is not linked to her. `Travel` is not a found name.
- GREEN: as designed. Ana is linked with `named`; `Travel` waits as a pending `filename_tag`
  with one item. When the identity is made after the import, the next draw links it and the found
  name is `matched`. The owner's name as a tag links nothing.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_tags.py
  tests/test_identities_authors.py tests/test_documents_people.py tests/test_organized_import.py`,
  then `python -m mypy --python-version 3.12 caixa`.
- [x] done
## Completion report

- **Outcome:**
  - **`identities.tags.sync_tags`** runs in `link_documents`, after `sync_authors`. For every
    organized name's tags:
    - a tag naming an identity, or a matched found name, links the document as `named` (never
      the owner);
    - a tag kept as a tag is left alone;
    - any other tag waits as a pending `filename_tag` found name, with its documents.
  - `link_documents` keeps `named` links current, so an identity made later picks its documents
    up at the next draw, and its pending found name becomes `matched`.
  - Today's person pages list tagged documents as "names them".
  - Only `author` found names will count in **Needs you** (ticket 10); this is recorded in the
    module text.
- **Files:** new `caixa/identities/tags.py`; `caixa/documents/people.py`; new
  `tests/test_identities_tags.py` (4 tests).
- **Errors:**
  - `person_links` had its two role placeholders written out, and a third role made its query
    fail, which its error handler hid as "no documents". Caught by a new test (confirmed RED);
    both queries now build their placeholders from `ROLES`.
  - The test used the deprecated `fitz` import; it uses `pymupdf`.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_tags.py
  tests/test_identities_authors.py tests/test_documents_people.py tests/test_organized_import.py
  tests/test_documents_pages.py`: 64 passed. mypy: 8 errors, the baseline.
- **Review:** clean.

## Notes

Append-only running log. Each entry dated.
