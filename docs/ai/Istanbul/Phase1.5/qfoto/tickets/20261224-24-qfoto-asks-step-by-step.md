---
id: 20261224-24-qfoto-asks-step-by-step
title: qfoto asks step by step
type: feature
priority: high
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on: []
subtasks: []
---
## Description

The maintainer, 2026-12-24: `qfoto` with nothing after it should walk through an import, as Chattr's menu does:
where the library should be, where to import from, copy or move, and the other options. And qfoto should be set
up inside its own checkout, as Caixa is, not in an environment elsewhere.

## Acceptance criteria

- [ ] `qfoto` alone, in a terminal, asks what to do; an import asks for the library, the photos, copy or move, and the settings of a new library, each with a usual answer where there is one.
- [ ] Before anything is written it says what will be done, with how many photos, how much there is to copy and how much room there is; saying no leaves nothing behind.
- [ ] A move is never the answer to an empty line.
- [ ] A wrong answer is explained and asked again. Paths can be typed, quoted, or dragged into the window.
- [ ] The number of workers is never asked.
- [ ] In a script, where nobody can answer, `qfoto` alone shows its usage as before; every command stays as it is.
- [ ] `./tools/install.sh` in a checkout installs exiftool, FFmpeg and qfoto in `.venv`, with a Python that all of qfoto's packages exist for.

## Context

`src/qfoto/cli.py`. Requirements, D28. pi-heif 1.4.0 has no ready-made package for Python 3.15, which Homebrew's
`python` is now.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: The interview
Files: `src/qfoto/interview.py`, `src/qfoto/cli.py`, `src/qfoto/library.py`, `tests/test_interview.py`; the Requirements (D28).
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: Set up in the checkout, and the README
Files: `tools/install.sh`, `README.md`, `tests/test_install.py`; the testing guide.
Verify: the same, and a real installation from a fresh clone.
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
