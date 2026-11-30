---
id: 20261130-03-authors-as-identities
title: "Authors as identities"
type: feature
priority: high
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on:
- 20261130-02-migration-8-identity-kinds-roles-and-found-names
subtasks: []
---

## Description

PDF authors become identities: those from the owner's organized file names at once, those the
model found as found names until matched. Matching an author links its documents to the identity
and files them under the identity's name.

## Acceptance criteria

- [ ] After an organized import, each author read from a file name is an identity: a business, or the person of that name when one exists.
- [ ] A model-found author is a pending found name (`author`), with its documents in `found_name_items`.
- [ ] Matching an author to an identity links its documents with the role `author` and moves its folder to the identity's name, recorded for undo.
- [ ] Renaming or merging an identity refiles the documents of the authors linked to it.
- [ ] A match is remembered as an alias of the identity and in author knowledge; the next import links by itself.

## Context

Requirements: R9, D8. `caixa/documents/authors.py`, `importing.py`, `people.py`, `author_knowledge.py`.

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
