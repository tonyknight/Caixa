---
id: 20261225-15-tools-install-sh-accepts-python-3-15-which-qfoto
title: tools/install.sh accepts Python 3.15, which qfoto cannot be installed with
type: bug
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Fixes backlog bug Phase1-QfotoIntegration-b1.

On a Mac whose python3 is 3.15, tools/install.sh stops at 'Building wheel for pi-heif'. qfoto reads HEIC with pi-heif, whose newest release (1.4.0) has ready-made packages for Python 3.10 to 3.14 only, so pip tries to compile it. Likely cause: tools/install.sh only checks for 3.10 or newer; tools/qfoto/tools/install.sh already stops at 3.14. All packages of Caixa, Chattr, qfoto and qaudio exist ready-made for 3.14 on Apple silicon (checked 2026-12-25). Workaround: brew install python@3.14, remove .venv, tools/install.sh --python python3.14. Suggested fix: choose a Python from 3.10 to 3.14 as qfoto's script does, have Homebrew install 3.14 when there is none, and say what to do when .venv was made with a newer one.

## Acceptance criteria

- [x] With no `--python`, a Python from 3.10 to 3.14 is chosen by itself, and Homebrew installs 3.14 when there is none
- [x] Where none will do, the script says so before it installs anything
- [x] A `.venv` made with another Python is left alone, and the script says how to remove it
- [x] The newest Python is the same in Caixa's script, qfoto's script and the README

## Context

`tools/qfoto/tools/install.sh` has had this limit from the start; its tests are the manner of these.

## Implementation plan

Status: done
Current task: 

### T01: The install script chooses a Python that everything exists for

- [x] T01
- **Files:** `tools/install.sh`, `README.md`, `tests/test_install_script.py`
- **Verify:** `python -m pytest tests/test_install_script.py tests/test_dependencies.py`
- [x] done
## Completion report

- **Outcome:** `tools/install.sh` chooses a Python from 3.10 to 3.14 by itself, has Homebrew install 3.14 when there is none, and otherwise says what is wrong before it installs anything. A `.venv` made with another Python is left alone, with the command that removes it.
- **Files:** `tools/install.sh`, `README.md`, `tests/test_install_script.py` (new)
- **Errors:** A `python3` that does not run (a Mac without Apple's command-line tools) stopped the script without a word; found on reading it through, now covered by a test.
- **Verify:** 21 tests passed (11 of the first 13 failed before the change); the script ran for real in a fresh copy on Linux with Python 3.13. Not tried on a Mac.

## Review

2026-12-25, in session: clean. The limit stands in two scripts and the README; a test holds them together.

## Notes

Append-only running log. Each entry dated.
