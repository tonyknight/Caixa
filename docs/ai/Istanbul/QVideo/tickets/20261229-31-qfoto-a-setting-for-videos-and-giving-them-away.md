---
id: 20261229-31-qfoto-a-setting-for-videos-and-giving-them-away
title: 'qfoto: a setting for videos, and giving them away'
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

qfoto on its own takes videos in unless its owner switches that off; and it can hand its videos over.

## Acceptance criteria

- [x] With the setting off, videos in a folder are left where they are, and the summary says so.
- [x] What is known of a video is handed over with it: date, people, keywords, captions, place, albums.
- [x] For whoever changes nothing, qfoto goes on as before.

## Context

Requirements: D42, D43; R22.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

A setting `videos` (true unless its owner says otherwise). Without it, a video in a folder is only looked at to see whether it is the clip of a photo that is there; nothing is copied, and the summary says how many were left. The setting can also be said for one import. For another program there are two calls: `videos` says what is known of each video and which albums have some, and `let_go` forgets those whose files have gone elsewhere, with their albums' entries, thumbnails and names. What was let go is remembered, so that an undo of an earlier import does not bring it back.

### T01: The setting

Files: `src/qfoto/config.py`, `intake.py`, `scan.py`, `cli.py`, `commands.py`; `tests/test_no_videos.py`

`videos: true` in library.yaml with its explanation. When off: an import looks at a video where it is and takes it in only as a clip; a scan and a rebuild do the same with what lies in the Master Folder; videos that are in the library stay. `take_in(…, videos=)` says it for one import, and for a new library; `take_videos(root, on)` changes it. The summary has a line.

Verify: `python -m pytest -q tests/test_no_videos.py tests/test_config.py tests/test_intake.py tests/test_scan.py tests/test_live.py`

- [x] done

### T02: Giving videos away

Files: `src/qfoto/giving.py`, `commands.py`, `keeping.py`; `tests/test_giving.py`; the Rules, the Schema, the guide for other programs, README

`videos(root)`: each video that is no clip, with fingerprints, path, date and offset, people, keywords, nested tags, caption, place, position, sidecars; and the albums that have some, with their videos in order. `let_go(root, paths)`: forgets those whose file is not there any more. `keeping` lets them go again after it has put an older database back.

Verify: `python -m pytest -q tests/test_giving.py tests/test_keeping.py tests/test_documents.py`; `python -m mypy`

- [x] done

## Completion report

- **Outcome:** qfoto has a setting `videos`, true unless its owner says otherwise. Without it an import only looks at a video where it is, to see whether it is the clip of a photo that is there; the rest stays, is not even copied, and the summary says how many. A scan and a rebuild do the same in the Master Folder. It can be said for one import too. For another program: `videos` hands over what is known of each video and which albums have some, `let_go` forgets those whose file has gone, and an undo of an earlier import does not bring those back.
- **Files:** tools/qfoto: giving.py (new), config, intake, scan, live, rebuild, keeping, commands, cli; README, Rules, Schema, the guide for other programs; the twins in Phase1.5/qfoto; tests/test_no_videos.py and test_giving.py (new); Backlog_Bugs.md (QVideo-b4)
- **Errors:** Found: a video whose camera clock was never set is filed under 1904 (QVideo-b4, in the backlog, not fixed here). A dry run got the setting twice; put right.
- **Verify:** test_no_videos 8 and test_giving 3; test_config, intake, scan, live, keeping, rebuild, commands, cli, library 217 with one failing (calls not yet written down), then with the documents 99 of commands, documents, schema, no_videos, giving, config, keeping, copying, interview passed; mypy clean. Caixa: test_photos_import, undo, library 27 passed.

## Review

Clean. A rebuild of a library that takes in no videos leaves out also those it had taken in before the setting was changed: they stay in their folder. This is said in the Rules. For Caixa it means that the setting is changed only once the videos have moved.

## Notes

Append-only running log. Each entry dated.
