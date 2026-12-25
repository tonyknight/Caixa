---
id: 20261225-22-documentation-the-testing-guide-and-the
title: Documentation, the testing guide and the completion report
type: chore
priority: medium
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-21-every-mode-end-to-end
subtasks: []
---
## Description

What a listener, an heir and the maintainer read; the project's verify command; the maintainer's trial.

## Acceptance criteria

- [x] qaudio's README takes someone new from installing it to listening; its commands, searches and links are followed by a test.
- [x] The note in `.qaudio/`, how to write a playlist and a template, and Caixa's README and `Development.md`.
- [x] A testing guide for a real library, Safari and Firefox.
- [x] The project verify command is run, and the completion report written.

## Context

Requirements: R20.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task:

### T01: qaudio's README, and a way to install it
- Files: `tools/qaudio/README.md`, `tools/qaudio/tools/install.sh` (new, in the manner of qfoto's), two pictures in `tools/qaudio/docs/`; `tools/qaudio/tests/test_documents.py`.
- From installing it to listening, then searching, playlists by hand and with an assistant, spoken word, look-ups, templates, what is where, and what it does with your files. A test tries every command, search, link and example in it.
- Verify: `python -m pytest -q tests/test_documents.py`; `./tools/install.sh` run in a fresh copy
- [x] done

### T02: Caixa's own documents, and the testing guide
- Files: `README.md`, `Development.md`; `docs/ai/Istanbul/Phase1QAudio/(2026-12-25) Phase1QAudio Testing guide.md` (new).
- What qaudio is and where it stands. The guide: a real library step by step, what to look at, and what only Safari and Firefox can show.
- Verify: `python -m pytest -q tests` of the documents and the mirror in Caixa; its links lead somewhere
- [x] done

### T03: The project verified, and its report
- Files: `docs/ai/Istanbul/Phase1QAudio/(2026-12-25) Phase1QAudio Completion.md`.
- The project verify command, once, its independent parts side by side; then the report.
- Verify: the project verify command of the Requirements
- [x] done

## Completion report

## Notes

Append-only running log. Each entry dated.

### 2026-12-25
The project verify command, in its parts side by side: 171 tests of the page passed; Caixa's whole Python suite, qaudio's and qfoto's in it, 4,096 passed, 75 skipped (OCR is not installed here), 4 failed, the same four as before this project; mypy clean.
