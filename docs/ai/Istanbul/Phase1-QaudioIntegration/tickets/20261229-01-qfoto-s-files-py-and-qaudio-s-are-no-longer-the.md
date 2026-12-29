---
id: 20261229-01-qfoto-s-files-py-and-qaudio-s-are-no-longer-the
title: qfoto's files.py and qaudio's are no longer the same
type: bug
priority: low
status: done
created: 2026-12-29
updated: 2026-12-29
closed: 2026-12-29
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Fixes backlog bug Phase1-QaudioIntegration-b3.

tests/test_shared_with_qfoto.py fails for files.py since d36abc4: size_in_words was added to qfoto's copy only. Nothing in either tool works wrongly; the test keeps the two copies alike. Suggested fix: the same function in qaudio's files.py, or files.py taken out of SAME. Found in the whole suite run for 20261228-03.

## Acceptance criteria

- [x] `tests/test_shared_with_qfoto.py` passes for every file.
- [x] qaudio's questions say sizes as before.

## Context

qaudio had the same function already, as `_size` in `interview.py`. It moves into `files.py`, where qfoto has it.

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: One place for sizes in words

- Files: `tools/qaudio/src/qaudio/files.py`, `interview.py`
- Verify: `python -m pytest -q tests/test_shared_with_qfoto.py`, and `python -m pytest -q tests/test_interview.py` in `tools/qaudio`

- [x] T01
- [x] done

## Completion report

- **Outcome:** The files that qfoto and qaudio share are the same again: sizes are put into words in files.py in both.
- **Files:** tools/qaudio: files.py, interview.py
- **Errors:** None.
- **Verify:** test_shared_with_qfoto passes, and so do the 693 tests of qaudio. Caixa's whole suite: 4,292 pass; 4 fail that need OCR tools and failed before.

## Review

2026-12-29, in session. No critical, important or minor findings.

## Notes

Append-only running log. Each entry dated.
