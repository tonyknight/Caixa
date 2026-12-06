---
id: 20261206-01-per-identity-counts-and-honest-estimates
title: Per-identity counts and honest estimates
type: feature
priority: medium
status: done
created: 2026-12-06
updated: 2026-12-06
closed: 2026-12-06
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

`maintenance.groups(task)` lists, per identity, the documents and pages needing OCR, a summary, or embeddings, with the time divided by the Workers setting; `documents.reprocess` and `documents.embed` can be limited to chosen identities or documents. Requirements R17, R18, D7.

## Acceptance criteria

- [ ] `maintenance.groups` gives one row per identity (documents, pages, seconds) for `text`, `summary` and `embed`, with totals and the workers
- [ ] Estimates are the measured speed divided by the Workers setting
- [ ] `documents.reprocess` and `documents.embed` run only the identities or item ids given
- [ ] `maintenance.groups` and any new commands are in the protocol list and have a `caixa` command

## Context

Requirements R16-R24 and D5-D9 (amended 2026-12-06); the plan approved 2026-12-06; the tickets 20261205-01 to 09 it builds on.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: `maintenance.groups(box, task, identities)` reads the same rows as `candidates` and says, for `text` (OCR), `summary` and `embed`, which documents need the task (`_needs`): OCR as before; a summary for a document with text, no summary and not locked or a probable duplicate; an embedding for a document with text and no vectors. Documents are grouped by identity (`""` for none), biggest first, each with documents, pages, seconds and the seconds divided by the Workers setting; the totals and the `basis` come with it. `maintenance.item_ids` gives the documents of chosen identities. `documents.reprocess` and `documents.embed` take `identities` (and `item_ids`); an empty list is refused, an identity with no documents waiting runs nothing. Every run already uses the Workers setting through `in_parallel`.

### T01: groups and item ids
Files: `caixa/documents/maintenance.py`, `tests/test_documents_groups.py` (new)
Verify: `python -m pytest tests/test_documents_groups.py -q -k "not service and not embedding_only and not ocr_for and not no_one and not command"`
- [ ] todo
- [x] done
### T02: service, runs by identity, command, protocol
Files: `caixa/service.py`, `caixa/cli.py`, `tests/test_documents_groups.py`, `tests/test_worker_protocol.py`
Verify: `python -m pytest tests/test_documents_groups.py tests/test_worker_protocol.py -q`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `caixa/documents/maintenance.py` gains `groups(box, task, identities)` (who needs OCR, a summary or an embedding, one group per identity with documents, pages, seconds and the seconds divided by the Workers setting, totals, the workers and the basis) and `item_ids`; `candidates` and the filter take several `identities` (`""` is the documents with none). `documents.reprocess` and `documents.embed` take `identities` (and `item_ids`) and run only those documents with the Workers setting; an empty list is refused. Service `maintenance.groups`, command `caixa documents maintenance --groups text|summary|embed`.
- **Files:** `caixa/documents/maintenance.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_documents_groups.py` (new), `tests/test_worker_protocol.py`
- **Errors:** no scan in the box has an identity at import here, so the identity tests give one scan an author directly; the first summary-count test wrongly equalled the documents with text (a locked file or a probable duplicate cannot be read, so they are left out of summaries, not of embeddings)
- **Verify:** `python -m pytest tests/test_documents_groups.py tests/test_worker_protocol.py -q`; full Python suite (2621) and web suite (367) green at close

## Notes

Append-only running log. Each entry dated.
