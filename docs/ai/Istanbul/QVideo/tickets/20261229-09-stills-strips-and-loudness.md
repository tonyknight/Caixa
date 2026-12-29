---
id: 20261229-09-stills-strips-and-loudness
title: Stills, strips and loudness
type: feature
priority: high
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

A still and a strip of small pictures for every video, and even volume for entertainment.

## Acceptance criteria

- [x] A black beginning is not taken for the still, and a picture beside the video is used before one from it.
- [x] Stills are made on every core but one, after one can already watch, and go on where they stopped.
- [x] What cannot be decoded gets a plain tile with its name.
- [x] Home videos are played as they are.

## Context

Requirements: D26, D27; R6.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

Two things are made after the videos came in, each by the workers and each going on where it stopped: pictures, and in an entertainment vault how loud every video is. What is made comes onto the page every now and then, not only at the end.

### T01: Taking pictures

Files: `tools/qvideo/src/qvideo/stills.py`

The still from beside the video, or from inside it, never one of a single colour; the strip; one run of FFmpeg for all of them, with a limit on how many large pictures are held at once.

Verify: `python -m pytest -q tests/test_stills.py`

- [x] done

### T02: Making them all

Files: `tools/qvideo/src/qvideo/{stills,afterwards}.py`

On every core but one, onto the page every now and then, going on where it stopped; what cannot be decoded is noted as such; pictures of nothing go.

Verify: `python -m pytest -q tests/test_stills.py`

- [x] done

### T03: Even volume

Files: `tools/qvideo/src/qvideo/loudness.py`

As in qaudio, for each video by itself; for purposes with `even_volume` only.

Verify: `python -m pytest -q tests/test_loudness.py`

- [x] done

### T04: In the command

Files: `tools/qvideo/src/qvideo/cli.py`

`qvideo import` goes on with both, and says that one can watch meanwhile.

Verify: `python -m pytest -q tests/test_cli.py`

- [x] done

## Completion report

- **Outcome:** After an import each video gets its still, from the picture beside it or from inside, never of a single colour when there is another, and a strip of ten small pictures. One run of FFmpeg takes all of them, using pictures that stand by themselves in the file where that is enough. In entertainment how loud each video is is measured once. Both are done on every core but one, come onto the page every now and then, and go on where they stopped.
- **Files:** tools/qvideo/src/qvideo/{stills,loudness,afterwards,undo,cli}.py, the Rules, tests/test_{stills,loudness}.py
- **Errors:** None left. The first way of taking ten pictures in one run took 3.6 seconds for a video in full HD; it is half a second now.
- **Verify:** `python -m pytest -q tests -n 3`: 409 passed; `python -m mypy`: no issues. The made-up family was brought in with `qvideo import` and looked at in both vaults, light and dark.

## Review

Criteria: a black beginning and the picture beside (test_stills); every core but one, bit by bit, going on (test_all_of_them, test_the_page_has_them_bit_by_bit); what cannot be decoded (noted, and the page draws its name); home videos are not measured (test_loudness). No findings that stop it. Minor: the strip is shown by the page in tickets 11 and 12.

## Notes

Append-only running log. Each entry dated.
