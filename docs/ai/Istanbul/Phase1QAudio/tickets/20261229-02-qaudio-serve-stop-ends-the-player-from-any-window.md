---
id: 20261229-02-qaudio-serve-stop-ends-the-player-from-any-window
title: qaudio serve --stop ends the player from any window
type: feature
priority: medium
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

What is this ticket and why does it exist?

## Acceptance criteria

- [x] `qaudio serve --stop` ends every player this person has running, from any window, and says which; with a folder, only that folder's.
- [x] It waits until the player is gone, so that it can be started again at once.
- [x] Nobody else can end it: a page on the web cannot, nor another person on the same computer.
- [x] Nothing is written into the vault for it. A note left by a player that crashed is removed.
- [x] With nothing running, it says so; a player of an earlier qaudio is named, and how it is ended.

## Context

The maintainer typed `qaudio serve --stop`, which did not exist, and asked for it before the project closes (2026-12-29). Caixa has the same option.

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: A note with a key while it serves, and the request that ends it

- Files: `src/qaudio/running.py` (new), `serve.py`, `cli.py`, `tests/test_running.py` (new), `tests/conftest.py`, README, Requirements R16
- Verify: `python -m pytest -q tests/test_running.py tests/test_serve.py tests/test_cli.py`

- [x] T01
- [x] done

## Completion report

- **Outcome:** `qaudio serve --stop` ends all players of this person, or that of one folder, from any window. While it serves, the command keeps a note in the person's own folder (not in the vault), with a key that only they can read; without it a request to stop is refused.
- **Files:** `running.py`, `serve.py`, `cli.py`, `tests/test_running.py`, `tests/conftest.py`, README, Requirements R16
- **Errors:** A player started on a folder with a single vault was not found again by that folder; found by trying it, and mended with a test.
- **Verify:** 8 new tests; `pytest` 710 passed; `mypy` clean; tried with two players at once.

## Review

2026-12-29: clean. No process is ended by its number, which might be another's by then.

## Notes

Append-only running log. Each entry dated.
