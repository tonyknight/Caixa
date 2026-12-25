---
id: 20261224-24-qfoto-asks-step-by-step
title: qfoto asks step by step
type: feature
priority: high
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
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

- [x] `qfoto` alone, in a terminal, asks what to do; an import asks for the library, the photos, copy or move, and the settings of a new library, each with a usual answer where there is one.
- [x] Before anything is written it says what will be done, with how many photos, how much there is to copy and how much room there is; saying no leaves nothing behind.
- [x] A move is never the answer to an empty line.
- [x] A wrong answer is explained and asked again. Paths can be typed, quoted, or dragged into the window.
- [x] The number of workers is never asked.
- [x] In a script, where nobody can answer, `qfoto` alone shows its usage as before; every command stays as it is.
- [x] `./tools/install.sh` in a checkout installs exiftool, FFmpeg and qfoto in `.venv`, with a Python that all of qfoto's packages exist for.

## Context

`src/qfoto/cli.py`. Requirements, D28. pi-heif 1.4.0 has no ready-made package for Python 3.15, which Homebrew's
`python` is now.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The interview
Files: `src/qfoto/interview.py`, `src/qfoto/cli.py`, `src/qfoto/library.py`, `tests/test_interview.py`; the Requirements (D28).
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`
- [x] done

### T02: Set up in the checkout, and the README
Files: `tools/install.sh`, `README.md`, `tests/test_install.py`; the testing guide.
Verify: the same, and a real installation from a fresh clone.
- [x] done

## Completion report

- **Outcome:** `qfoto` alone, in a terminal, asks what to do: import, open the gallery, make albums, bring a library up to date. An import asks for the library, the photos, copy or move, and a new library's settings; it then says how many photos there are, how much there is to copy and the room for it, and starts when told to. `./tools/install.sh` sets qfoto up in `.venv` inside its checkout, as Caixa's does, with a Python that pi-heif has a package for.
- **Files:** `src/qfoto/interview.py`, `src/qfoto/cli.py`, `src/qfoto/library.py`, `tools/install.sh`, `README.md`, `tests/test_interview.py`, `tests/test_install.py`; the Requirements (D28), the testing guide.
- **Errors:** `brew install python` now brings 3.15, for which pi-heif has no ready-made package, so qfoto could not be installed with it. The installer and the README ask for 3.14.
- **Verify:** `python -m pytest -q tests`: 592 passed; `python -m mypy`: no issues in 40 files. The interview was also answered in a real terminal, and the installer run from a fresh clone, twice, and refused an environment of Python 3.15.

## Review

2026-12-24, in session. **Verdict: clean, two minors.**

- *Minor:* the installer was run on Linux; its Mac steps are tested with stand-ins for Homebrew and Python.
- *Minor:* it does not remember the library from one run to the next, as that would need a file of its own outside the library.

## Notes

Append-only running log. Each entry dated.
