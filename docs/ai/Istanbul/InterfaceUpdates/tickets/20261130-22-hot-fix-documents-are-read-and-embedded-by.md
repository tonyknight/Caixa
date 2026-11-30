---
id: 20261130-22-hot-fix-documents-are-read-and-embedded-by
title: 'Hot fix: documents are read and embedded by several workers at once'
type: bug
priority: high
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: in-progress
current_task: T03
---
## Description

The maintainer's import of about 2,000 PDFs spent hours in the reading stage with the CPU near
5%, although 12 workers are set. Reading by a model (`enrich_documents`) is a plain loop: one
document at a time, each with two or three model calls in a row (classify, the type's fields, a
second look). The Apple Intelligence client already runs as many helpers as the Workers setting,
but only one is ever busy. Embedding for search by meaning is the same loop, and a local endpoint
is given one worker by design (`LOCAL_WORKERS = 1`).

The maintainer's rule (D15): long jobs always use several workers, wherever the work can be
shared out.

## Acceptance criteria

- [ ] Documents are read by as many model calls at once as the Workers setting, whatever the
      provider (Apple Intelligence or an endpoint).
- [ ] What is read is saved, reconciled and filed one document at a time, as each answer comes;
      the session log and progress are written from one place.
- [ ] Stopping after failures in a row, cancelling, and a document's own error behave as before.
- [ ] A document with an organized name skips the type's call, and the second look when its name
      gives the author and a possible date.
- [ ] Embedding runs as many documents at once as the Workers setting, saving one at a time.
- [ ] The rule is recorded: Requirements D15 and AGENTS.md.

## Context

Requirements: D15 (added with this ticket). `caixa/documents/enrich.py`, `caixa/documents/embeddings.py`, `caixa/summaries.py` (`workers`), `caixa/apple_intelligence.py` (the helper pool).

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T03

**Design:**

- **`caixa/parallel.py`** (new), `in_parallel(items, ask, save, workers, stop)`:
  - `ask(item)` runs on up to `workers` threads at once;
  - `save(item, future)` runs on the caller's thread as each finishes, in the order they finish;
  - `items` is drawn lazily, on the caller's thread, only as a thread comes free;
  - when `stop()` is true no new item starts, but those already asked are still saved;
  - an exception from `save` (a cancel) stops new work, cancels what has not started, and is
    raised once the running calls end.
- **`enrich_documents`:**
  - each document's input is prepared (and marked `processing`) as it is drawn;
  - its model calls (`read`, then `classify_type`) are the `ask`;
  - recording, reconciling and filing (`_read_one`'s second half, now `_save_reading`) is the
    `save`, with the session log and progress;
  - the workers are the Workers setting (`settings.workers`), for every provider;
  - failures in a row stop new work as before.
- **Organized names:** `_organized(master, item_id)` reads the document's organized name.
  - With one, the type's call (`classify_type`) is skipped: the owner's name names it, and the
    type's fields are not needed to file it.
  - The second look is skipped when the name gives the author and a date that can be
    (`read(..., second_look=False)`).
- **`embed_documents`:** the passages of each document are prepared as drawn; the batches sent to
  the embedding model are the `ask`; writing the vectors is the `save`; same workers.
- **D15** is written into the Requirements, and as a rule in AGENTS.md's project-specific section.

### T01: Work shared out, saved one at a time

- Files: new `caixa/parallel.py`; new `tests/test_parallel.py`.
- RED: no `in_parallel`.
- GREEN: with 4 workers and 12 items that each wait, at most 4 run at once and more than 1 does.
  Saves happen on the caller's thread. Items are drawn only as threads come free. `stop()` ends
  new work but saves what started. An exception from a save is raised, and no new item starts.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_parallel.py`, then `python -m mypy
  --python-version 3.12 caixa`.
- [x] done
### T02: Documents read by several workers at once

- Files: `caixa/documents/enrich.py`; `tests/test_documents_enrich.py`.
- RED: with a stand-in client that answers from the organized fixtures and records overlapping
  calls, and Workers at 4, no two calls overlap. An organized document is asked for its type's
  fields.
- GREEN: calls overlap, up to 4. Every document is read and filed as before (the organized
  fixtures' known answers). An organized document gets one call when its name gives the author and
  date. The existing enrich tests pass.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_documents_enrich.py
  tests/test_organized_import.py tests/test_identities_authors.py tests/test_documents_prepare.py
  tests/test_session_log_reading.py`, then mypy.
- [x] done
### T03: Documents embedded by several workers at once, and the rule recorded

- Files: `caixa/documents/embeddings.py`; `tests/test_documents_semantic.py`; the Requirements
  (D15); `AGENTS.md`.
- RED: with Workers at 4, embedding calls never overlap.
- GREEN: they do, and every document's vectors are written as before.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_documents_semantic.py
  tests/test_documents_search.py`, then mypy.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
