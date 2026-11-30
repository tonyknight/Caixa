---
id: 20261130-23-every-long-job-uses-the-workers-setting
title: "Every long job uses the Workers setting"
type: bug
priority: high
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on: []
subtasks: []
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

To be planned.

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
