---
id: 20261130-23-every-long-job-uses-the-workers-setting
title: Every long job uses the Workers setting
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

D15 (the maintainer's rule): long jobs always use several workers, wherever the work can be
shared out. Hot fix `20261130-22` applied it to reading and embedding documents. A look through the
code found these still working one item at a time:

- **Mail summaries and translations with a local endpoint** get one worker
  (`caixa/translation.py`, `LOCAL_WORKERS = 1`, used by `summaries.workers`). An endpoint on the
  internet gets 4; Apple Intelligence gets the Workers setting.
- **`caixa documents reprocess`** OCRs one document after another (`caixa/documents/reprocess.py`).
- **The dry run (`caixa documents prepare`)** runs Apple Intelligence's import and the local
  model's one after the other (`caixa/documents/prepare.py`), though they use different models.

## Acceptance criteria

- [ ] Summaries and translations with a local endpoint use the Workers setting.
- [ ] `documents reprocess` OCRs as many documents at once as the Workers setting, saving one at
      a time.
- [ ] The dry run's two imports run at the same time.
- [ ] Each is shown by a test that counts work overlapping, as in `20261130-22`.

## Context

Requirements: D15. `caixa/parallel.py` (`in_parallel`); hot fix `20261130-22`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T03

**Design:**

- **`in_parallel(..., processes=True)`** asks in separate processes (spawned, as the import's
  examining is), for work that is the computer's own, such as OCR. OCRmyPDF's API is not meant to
  run in several threads of one process. `ask` and the items must then be picklable.
- **`documents.reprocess`:** each document's archived file and OCR options are the item; the
  module-level `_examine_item` (OCR and validation, as at import) is the `ask`, in processes;
  replacing the file, the records, the run and the session log are the `save`. Workers: the
  Workers setting.
- **Summaries and translations** with a local endpoint use the Workers setting
  (`summaries.workers`, `translation.workers`). An endpoint on the internet keeps at most 4
  (`REMOTE_WORKERS`), since such services limit how fast they may be asked: the one case where
  the rule's "wherever possible" holds back.
- **The dry run:** its two imports (Apple Intelligence's and the local model's) run at the same
  time, through `in_parallel` with two workers. Each is its own throwaway box with its own session
  log (a context variable, so one per thread), and each uses the Workers setting inside.

### T01: Processes in in_parallel, and reprocess by several workers

- Files: `caixa/parallel.py`, `caixa/documents/reprocess.py`; `tests/test_parallel.py`,
  `tests/test_pdf_reprocess.py`.
- RED: `in_parallel` has no `processes`; `reprocess` does not go through `in_parallel`.
- GREEN: with `processes=True`, work runs in more than one process at once (pids and overlapping
  times). `reprocess` asks with the Workers setting and `processes=True` (seen by wrapping
  `in_parallel`), and the existing reprocess tests pass.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_parallel.py
  tests/test_pdf_reprocess.py`, then `python -m mypy --python-version 3.12 caixa`.
- [x] done
### T02: Summaries and translations with a local endpoint use the Workers setting

- Files: `caixa/summaries.py`, `caixa/translation.py`; `tests/test_summaries.py`,
  `tests/test_translation.py`.
- RED: with a local endpoint and Workers at 8, both give 1.
- GREEN: 8. An endpoint on the internet gives at most 4. Apple Intelligence is unchanged.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_summaries.py
  tests/test_translation.py`, then mypy.
- [x] done
### T03: The dry run's two imports at the same time

- Files: `caixa/documents/prepare.py`; `tests/test_documents_prepare.py`.
- RED: with both models set and `_run` replaced by a stand-in that waits and records the times,
  the two runs never overlap.
- GREEN: they overlap; the preview is written as before; the existing prepare tests pass.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_documents_prepare.py`, then mypy.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
