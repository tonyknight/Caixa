---
id: 20261229-02-the-years-total-counts-audio-kept-so-by-a-test
title: 'The Years total counts audio: kept so by a test'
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

- [x] With audio in the box, the years at the top of the dashboard begin with its oldest recording.
- [x] A test fails if that ever changes.

## Context

Listed as open by mistake: ticket 20261228-01 brought it already. Tried with a made-up box: 1 year (2024) before, 49 years (1976–2024) after a vault came in.

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: A test for the years at the top

- Files: `tests/test_audio_pages.py`, Requirements D16
- Verify: `python -m pytest -q tests/test_audio_pages.py`

- [x] T01
- [x] done

## Completion report

- **Outcome:** The years at the top of the dashboard count audio already, since 20261228-01. A test holds that now, and D16 says so.
- **Files:** `tests/test_audio_pages.py`, Requirements D16
- **Errors:** None.
- **Verify:** `tests/test_audio*.py`: 70 passed. A made-up box: 1 year (2024) with messages only, 49 years (1976 to 2024) with a vault of songs.

## Review

2026-12-29: clean.

## Notes

Append-only running log. Each entry dated.
