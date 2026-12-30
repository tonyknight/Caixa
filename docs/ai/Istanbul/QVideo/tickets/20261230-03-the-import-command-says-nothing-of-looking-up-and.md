---
id: 20261230-03-the-import-command-says-nothing-of-looking-up-and
title: The import command says nothing of looking up, and running an import again
  waits for it
type: bug
priority: low
status: done
created: 2026-12-30
updated: 2026-12-30
closed: 2026-12-30
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Fixes backlog bug QVideo-b3.

caixa import audio (and video) with a plain folder starts looking up artists and ends at once. The look-up is then marked as interrupted, and goes on when the box is opened in Caixa's window, but the command does not say so. Running the same import again (caixa jobs, again) waits until everyone is looked up, which can take hours, and says so. Both should do the same: say that it goes on in the window, or wait. Found in 20261229-28.

## Acceptance criteria

- [x] caixa import and caixa jobs --again (caixa again) end when the import is done, and both say that looking up goes on in Caixa’s window.
- [x] A result printed for a program stays as it is: the sentence is said beside it.

## Implementation plan

Status: done
Current task: 

Both commands end the same way. Looking up can take hours, and goes on by itself when the box is open in the window, so neither waits.

### T01: The same end for both

Files: caixa/cli.py, tests/test_video_lookup.py, docs/Documentation/Collector.md

One place that prints a result and what comes after it; no waiting in caixa again.

Verify: python -m pytest -q tests/test_video_lookup.py tests/test_audio_lookup.py

- [x] done

## Completion report

- **Outcome:** caixa import and caixa again end when the import is done, and both say that looking up the artists goes on in the window. A result asked for with --json is as it was.
- **Files:** caixa/cli.py, docs/Documentation/Collector.md, tests/test_video_lookup.py
- **Errors:** None.
- **Verify:** The new test failed before; test_video_lookup 6, test_audio_lookup and test_cli_commands 27 passed; mypy 41 as before.

## Review

Clean.

## Notes

Append-only running log. Each entry dated.
