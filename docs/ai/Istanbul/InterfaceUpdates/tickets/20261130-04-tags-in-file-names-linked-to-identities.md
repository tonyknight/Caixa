---
id: 20261130-04-tags-in-file-names-linked-to-identities
title: Tags in file names linked to identities
type: feature
priority: high
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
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

- [ ] A tag that matches an identity's name or alias links the item with the role `named`.
- [ ] Any other tag is a found name with the source `filename_tag`, linked to its items.
- [ ] Such tags do not count in **Needs you**.
- [ ] An identity created or renamed later picks up the items whose tags name it, at the next update.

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
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
