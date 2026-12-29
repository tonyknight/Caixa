---
id: 20261229-33-every-mode-of-video-in-caixa-end-to-end
title: Every mode of video in Caixa, end to end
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

The whole way through a box, from the folder and served, with very large vaults.

## Acceptance criteria

- [x] Index, video, person, their page, photo, back: without a broken link, from the folder and served.
- [x] With 50,000 videos in each of two vaults, the box's index opens as quickly as without them.

## Context

Requirements: R17 to R21.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

The pieces were tried on their own; here the whole way through a box is walked, and a box with two vaults of 50,000 videos is drawn and opened.

### T01: Every link

Files: `tests/fixtures/links.py` (the walker of `tests/test_photos_links.py`, shared), `tests/test_photos_links.py`, `tests/test_video_links.py` (new)

A box with a chat, photos, songs, music videos and home videos, with people who are in several of them: every page that can be come to from the index is read, from the folder, served and read-only, and every link leads to something that is there, each video and vault it names included.

Verify: `python -m pytest -q tests/test_video_links.py tests/test_photos_links.py`

- [x] done

### T02: In a real browser

Files: `web/tests/e2e-video-way.test.ts` (new)

Index, video, person, their page, photo, back to the box; from the folder, served and read-only; nothing is refused and nothing is missing.

Verify: `npx vitest run tests/e2e-video-way.test.ts`

- [x] done

### T03: Two vaults of 50,000

Files: `tests/test_video_many.py` (new, slow)

How long the box takes to follow them, how large its index is with and without them, and how quickly the index opens in a browser.

Verify: `python -m pytest -q -s -m slow tests/test_video_many.py`

- [x] done

## Completion report

- **Outcome:** In a box with a chat, photos, songs, music videos and home videos every link that can be come to from the index leads to something that is there: from the folder, served and read-only. In a browser the way goes from the index to a person, a video of theirs, back to their page, a photo and the box, and nothing is refused or missing. With 50,000 videos in each of two vaults the index is 9 kB larger and opens as quickly as without them.
- **Files:** tests/fixtures/links.py (the walker, now shared), tests/test_photos_links.py, tests/test_video_links.py, tests/test_video_many.py (slow), web/tests/e2e-video-way.test.ts, web/tests/e2e-support.ts. No code of Caixa had to change.
- **Errors:** None in Caixa.
- **Verify:** test_video_links and test_photos_links: 9 passed. e2e-video-way: 3 passed (folder, served, read-only). test_video_many: passed; the first drawing 6.6 s, drawing again 3.8 s, what the find box is told 2.0 s. The index in Chromium, the median of 7: from the folder 55 ms with the 100,000 videos and 53 ms without; served 67 ms and 65 ms. The first result of the find box after 0.2 s, the page of the home videos whole after 0.25 s.

## Review

Read through once more: tests only. The numbers of the browser were measured by hand with the box that test_video_many keeps (CAIXA_KEEP); the test itself holds the size of the index and the times of drawing.

## Notes

Append-only running log. Each entry dated.
