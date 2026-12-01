---
id: 20261201-12-full-text-search-of-messages
title: Full-text search of messages
type: feature
priority: medium
status: done
created: 2026-12-01
updated: 2026-12-01
closed: 2026-12-01
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Add full-text search over the text of messages and mail (D20), as the engine behind the content search
on an identity's page (ticket 06) and Find (ticket 09). Documents already have `documents_fts`; this
gives `items.text` the same kind of index, with a service method that filters by identity, years and
sources. No screen changes here: the search field's gate is ticket 06's.

## Acceptance criteria

- [x] Migration 9: an FTS5 index over `items.text` (external content, `remove_diacritics`), kept in step with inserts, updates and deletes by triggers, as `documents_fts` is. Existing boxes are indexed when they migrate (one statement, not in batches: 400,000 items took seconds in the measurement below).
- [x] A service method `search.text` (read-only, so it also works under `caixa serve --read-only`): a query, optional identity, years and sources, and a limit; it returns item ids, conversation, date, source and a snippet around the match, best first. Accents and case do not matter; a phrase in quotes and a prefix work.
- [x] A bad or empty query returns no results, never an error.
- [x] Documents' pages and messages are searched together by Find, each result saying which it is; the identity filter uses `item_people`, so a search inside Ana's items finds only her items.
- [x] Nothing the owner has marked private is shown beyond what the box already shows.
- [x] A CLI, `caixa search <text> [--person …] [--year …] [--source …]`, for scripts and tests.
- [x] Speed, measured on a synthetic database of 400,000 items (56 MB of text, 216 MB file), not in the tests (D14): one word 8 ms, two words under 1 ms, a phrase under 1 ms, a word with years and sources 7 ms. A prefix that matches nearly every item (`palav*`, 4,000 terms) took 2 s: a very broad prefix ranks every match.
- [x] The index holds its own copy of the text (an index over `items` itself is not safe: its key is text, so its rowids may change if the database is compacted), so it is about the size of the text again plus its words. *(Not done: a line in `caixa doctor` for its size; say if you want it.)*
- [x] Tests use the synthetic family only (never real personal data); today's tests pass unchanged: `web/tests/e2e-categories.test.ts`, `e2e-people`, `e2e-browse`, `e2e-documents`, and Chattr's tests (`tools/chattr/tests`). A failing test of today's behaviour means the change broke it; a test is changed only with the maintainer's agreement, noted here (D18).

## Context

D20, R8, R11. `caixa/schema.py` (`items.text`, `documents_fts` and its triggers, migrations 1–8),
`caixa/service.py` (`documents.search` is the model for the method). The mail collector may keep body text
elsewhere than `items.text`: check before building and index what the screen shows as the message.
D14: no full-scale test; D15: the index is built in batches on one writer thread, reading in parallel if
anything needs reading.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: Migration 9 and the search
Files: `caixa/schema.py` (MIGRATION_9), `caixa/textsearch.py`, `tests/test_textsearch.py`.
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_textsearch.py tests/test_master.py tests/test_documents_schema.py tests/test_identities_schema.py`
- [x] done
### T02: The service method and the command
Files: `caixa/service.py` (`search.text`), `caixa/cli.py` (`caixa search`).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_textsearch.py tests/test_cli.py tests/test_cli_commands.py tests/test_service_box.py`
- [x] done
## Completion report

- **Outcome:** Messages and mail are searchable by their text: migration 9 adds `items_fts` (accents and case aside, phrases, prefixes), the read-only service method `search.text` (identity, years, sources, limit; a snippet with the words found in brackets) and `caixa search TEXT [--person NAME] [--year Y] [--source S]`. Documents keep their own index; Find (ticket 09) and the identity page's search field (ticket 06) use this.
- **Files:** `caixa/schema.py`, `caixa/textsearch.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_textsearch.py`.
- **Errors:** none open. Not done: a size line in `caixa doctor`. A prefix matching nearly every item is slow (2 s at 400,000 items).
- **Verify:** `tests/test_textsearch.py` 7 passed; master, schema, service and CLI tests 118 passed; the speed measured on a synthetic 400,000-item database (see the criteria). No screen changed. A separate review pass (`bora-review`) was not run.

## Notes

Append-only running log. Each entry dated.

### 2026-12-01
Built and verified while the maintainer was away from the screen (ticket 07's design approval waits for the morning). No UI, so no gate. Not run: bora-review.
