---
id: 20261229-34-documentation-testing-guide-and-completion-report
title: Documentation, testing guide and completion report for QVideo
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

Caixa's README and `Development.md`, qfoto's documents, the testing guide, the completion report.

## Acceptance criteria

- [x] The documents say what is true, and their commands were run.
- [x] The project verify command was run once.
- [x] The completion report is written.

## Context

Requirements: R24.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

What was built is written down where people look for it, every command in it is run, and the whole project is verified once.

### T01: The documents

Files: `README.md`, `Development.md`, `docs/Documentation/Collector.md`, `tools/qfoto/README.md` where it needs it

Videos are no longer said to be in `Photos/`; the import, the vaults, who is in them, looking after them, moving the videos of older boxes; what building it taught.

Verify: Each command is run once in a made-up box

- [x] done

### T02: The testing guide

Files: `(2026-12-29) QVideo Testing guide.md`

A part about Caixa: what to try by hand with real videos, moving them out of the photo library on a copy first.

Verify: Read through against the window

- [x] done

### T03: The whole project once

Files: `(2026-12-29) QVideo Completion.md`

The project verify command, and qfoto's and qaudio's gallery and page tests, as both were changed; the speed; then the completion report.

Verify: The project verify command of the Requirements

- [x] done

## Completion report

- **Outcome:** README, the collector guide and Development.md say where videos go now, what the two kinds of vaults are, who is in them, how to look after them, and how the videos of an older photo library move. The testing guide has a part about Caixa. Every command in them was run in a made-up box. The first run of all tests together showed that helpers of qvideo had names that qfoto and qaudio have too: those got names of their own, and a test now finds such a thing at once. qfoto can read an older library without changing it; qaudio and qvideo can now, too.
- **Files:** README.md, Development.md, docs/Documentation/Collector.md, the testing guide; caixa/collectors/photos.py (a capital letter); tools/qaudio and tools/qvideo database.py; tests of qvideo (inside_vaults.py, looked_up.py, video_lists.py, large_video_vault.py, made_up_video_client.py, made_up_video_sources.py), tests/test_shared_with_qfoto.py, test_worker_protocol.py, test_audio_import.py, test_video_lookup.py, test_video_many.py
- **Errors:** The first whole run had 33 failures and 35 errors, all but four from names shared between the tools or from lists in tests that did not know the newest methods. After the correction: only the four known ones.
- **Verify:** Whole Python suite: 5212 passed, 4 known failures, and the 6 of test_video_lookup.py run after it. Window: 507 passed. Pages in Node and Chromium: qvideo 63 and 96, qaudio 75 and 126, qfoto 38 and 87, none failed. mypy clean for qvideo, qaudio, qfoto; Caixa 41 as before. Speed at 50,000 videos in each vault: within all limits.

## Review

Clean. The documents were read against the window and the command line.

## Notes

Append-only running log. Each entry dated.
