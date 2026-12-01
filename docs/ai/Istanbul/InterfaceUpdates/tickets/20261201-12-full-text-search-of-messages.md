---
id: 20261201-12-full-text-search-of-messages
title: "Full-text search of messages"
type: feature
priority: medium
status: todo
created: 2026-12-01
updated: 2026-12-01
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

Add full-text search over the text of messages and mail (D20), as the engine behind the content search
on an identity's page (ticket 06) and Find (ticket 09). Documents already have `documents_fts`; this
gives `items.text` the same kind of index, with a service method that filters by identity, years and
sources. No screen changes here: the search field's gate is ticket 06's.

## Acceptance criteria

- [ ] Migration 9: an FTS5 index over `items.text` (external content, `remove_diacritics`), kept in step with inserts, updates and deletes by triggers, as `documents_fts` is. Existing boxes are indexed when they migrate, in batches, reporting progress.
- [ ] A service method `search.text` (read-only, so it also works under `caixa serve --read-only`): a query, optional identity, years and sources, and a limit; it returns item ids, conversation, date, source and a snippet around the match, best first. Accents and case do not matter; a phrase in quotes and a prefix work.
- [ ] A bad or empty query returns no results, never an error.
- [ ] Documents' pages and messages are searched together by Find, each result saying which it is; the identity filter uses `item_people`, so a search inside Ana's items finds only her items.
- [ ] Nothing the owner has marked private is shown beyond what the box already shows.
- [ ] A CLI, `caixa search <text> [--person …] [--year …] [--source …]`, for scripts and tests.
- [ ] Speed: a query on a synthetic box of 400,000 items answers in under a second (D14: measured on a built database, not by building a full-scale box in tests).
- [ ] The index adds no more than about the size of the text itself; the size is reported by `caixa doctor`.
- [ ] Tests use the synthetic family only (never real personal data); today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## Context

D20, R8, R11. `caixa/schema.py` (`items.text`, `documents_fts` and its triggers, migrations 1–8),
`caixa/service.py` (`documents.search` is the model for the method). The mail collector may keep body text
elsewhere than `items.text`: check before building and index what the screen shows as the message.
D14: no full-scale test; D15: the index is built in batches on one writer thread, reading in parallel if
anything needs reading.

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
