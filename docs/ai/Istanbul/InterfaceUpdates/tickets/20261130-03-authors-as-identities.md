---
id: 20261130-03-authors-as-identities
title: Authors as identities
type: feature
priority: high
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: Organized authors are identities; model authors wait as found names; match
  and follow refile
parent:
depends_on:
- 20261130-02-migration-8-identity-kinds-roles-and-found-names
subtasks: []
plan_status: done
---
## Description

PDF authors become identities: those from the owner's organized file names at once, those the
model found as found names until matched. Matching an author links its documents to the identity
and files them under the identity's name.

## Acceptance criteria

- [x] After an organized import, each author read from a file name is an identity: a business, or the person of that name when one exists.
- [x] A model-found author is a pending found name (`author`), with its documents in `found_name_items`.
- [x] Matching an author to an identity links its documents with the role `author` and moves its folder to the identity's name, recorded for undo.
- [x] Renaming or merging an identity refiles the documents of the authors linked to it.
- [x] A match is remembered as an alias of the identity and in author knowledge; the next import links by itself.

## Context

Requirements: R9, D8. `caixa/documents/authors.py`, `importing.py`, `people.py`, `author_knowledge.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

**Design (new package `caixa/identities/`, module `authors.py`):**

- **`sync_authors(master)`** runs before the document pages are drawn, beside `link_documents`
  (so at the end of every import, reading and correction). For each author with documents and no
  identity yet (`authors.person_id IS NULL`):
  1. A found name for it (`source = 'author'`, same folded name) that is `matched` gives its
     identity. One kept as a tag (`tag`) is left alone.
  2. Otherwise the identity of that name or alias (`people.match`) is taken. This keeps today's
     behaviour of linking a known person.
  3. Otherwise, when the author is named in one of the owner's organized file names (a document's
     `organized` field, read by `read_organized`), a new identity is made with its name, kind
     `business` (D8).
  4. Otherwise the author is a pending found name, with its documents in `found_name_items`
     (role `author`).

  An author given an identity marks its found name `matched`.
- **`link_documents`** links a document to its author's identity (`authors.person_id`), falling
  back to the name as today.
- **`match(box, master, found_id, person_id)`** matches a pending author name to an identity:
  - the found name becomes `matched`;
  - its author gets the identity, and is renamed to the identity's name, or merged into the
    author that already has it;
  - the old name becomes one of the identity's names (`aliases`, kind `name`, service `pdf`);
  - author knowledge learns the rename, as a rename does today;
  - it returns the files moved, for undo.
- **Refiling keeps organized names.** `documents.authors._refile` gives a document with an
  organized name `organized.rewrite(name, author=…)` as its file name. Today it would be renamed
  in Caixa's own pattern.
- **An identity's rename or merge refiles its authors.** `identities.authors.follow(box, master,
  person_id)` renames (or merges) every author of that identity to its name. The service's
  `people.rename` and `people.merge` call it and note the moves for undo. `master.merge_people`
  moves `authors.person_id` to the identity kept.

### T01: Authors get identities, or wait as found names

- Files: new `caixa/identities/__init__.py` and `caixa/identities/authors.py`;
  `caixa/documents/pages.py`, `caixa/documents/people.py`; new `tests/test_identities_authors.py`.
- RED: after an organized import (`organized_family`), the authors are not identities. After
  reading with the stand-in model, the model-found `João Costa` is not a pending found name.
- GREEN: `sync_authors` and the identity-first `link_documents`. An existing person of the same
  name is used, not duplicated. The owner's documents are never linked to the owner.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_authors.py
  tests/test_documents_people.py tests/test_organized_import.py`, then `python -m mypy
  --python-version 3.12 caixa`.
- [x] done
### T02: Matching an author to an identity

- Files: `caixa/identities/authors.py`, `caixa/documents/authors.py` (`_refile`),
  `tests/test_identities_authors.py`.
- RED: there is no `match`. Renaming an author whose documents have organized names writes
  Caixa's pattern.
- GREEN: `match` as designed, and `_refile` keeping organized names. A second import of a
  document by that name links by itself.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_authors.py
  tests/test_documents_reconcile.py tests/test_author_knowledge.py tests/test_organized_import.py`, then mypy.
- [x] done
### T03: An identity's rename or merge refiles its authors

- Files: `caixa/identities/authors.py` (`follow`), `caixa/service.py` (`people.rename`,
  `people.merge`), `caixa/master.py` (`merge_people`), `tests/test_identities_authors.py`.
- RED: renaming an identity leaves its documents under the old author's name; merging two
  identities drops the authors' link.
- GREEN: `follow`, called by both methods, with the moves noted for undo.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_authors.py
  tests/test_service_people.py tests/test_master.py`, then mypy.
- [x] done
## Completion report

- **Outcome:**
  - **`caixa/identities/`** (new): `fold`, `KINDS`, and `authors.py`.
  - **`sync_authors`** runs before every draw of the document pages, inside `link_documents`.
    Each author with documents gets an identity, in this order: its matched found name; the
    identity of that name or alias; or a new business when the owner's organized file names name
    it (D8). Otherwise it waits as a pending found name, with its documents.
  - **Documents link to their author's identity first** (role `author`).
  - **`match`** makes a found author name `matched`. The author takes the identity and its name
    (renamed, or merged into the author that has it), so its folders follow. The old name becomes
    an alias of the identity (kind `name`, service `pdf`), so later documents by it link by
    themselves.
  - **`follow`**: renaming an identity, or merging another into it, gives its authors its name
    and refiles their documents (moves noted for undo). `merge_people` moves the authors' link.
  - **Found along the way:** renaming an author (`documents.authors._refile`) wrote Caixa's own
    pattern over the owner's organized names. It now rewrites only the author's brackets, and
    leaves a name with no author as it is.
- **Files:** new `caixa/identities/__init__.py` and `caixa/identities/authors.py`;
  `caixa/documents/people.py`, `caixa/documents/authors.py`, `caixa/master.py`,
  `caixa/service.py`; new `tests/test_identities_authors.py` (8 tests).
- **Errors:** a test helper read `people.list` as a list (it is `{"people": […]}`); fixed in the
  test.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_identities_authors.py
  tests/test_documents_people.py tests/test_organized_import.py tests/test_documents_prepare.py
  tests/test_documents_pages.py tests/test_documents_view.py tests/test_documents_reconcile.py
  tests/test_author_knowledge.py tests/test_service_people.py tests/test_master.py
  tests/test_undo.py tests/test_categories.py`: all passed (41, 54, 96, 58 across the runs).
  mypy: 8 errors, the baseline.
- **Review (minors):** `documents.people._fold` duplicates `identities.fold`; `sync_authors`
  reads every organized name on each draw (quick at the maintainer's 2,000 documents).

## Notes

Append-only running log. Each entry dated.
