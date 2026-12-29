---
id: 20261229-32-the-videos-of-the-photo-library-move-to-video
title: The videos of the photo library move to `Video/`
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

The move in Caixa, and one import for photos and videos.

## Acceptance criteria

- [x] What would happen is said first: how many move, how many clips stay, which albums have videos.
- [x] Every video is in one of the two places at every moment, and what was known of it is known afterwards.
- [x] Stopped at each step in turn and started again, it ends the same.
- [x] The undo of an earlier photo import takes no moved video with it.
- [x] One import of a mixed folder sends photos to `Photos/` and videos to `Video/`, and one undo takes both out.

## Context

Requirements: D40, D43 to D45; R21.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

qfoto says what it knows of its videos and lets them go (ticket 31); qvideo moves files safely, with their fingerprints. This ticket has Caixa put the two together, in a step that writes down first what it is about to do, and goes on from there. The facts of a video are in the file, its sidecar and its name, which both tools read, so only the albums have to be handed over. A mixed folder goes through the same two calls.

### T01: qvideo: only these files, and a playlist from another program

Files: tools/qvideo/src/qvideo/{commands,importer,source,playlists}.py, the guide for other programs, tests/test_given_files.py

`take_in(only=…)` brings in the files that are named and nothing that lies beside them but sidecars and subtitles; `Video.file` is the fingerprint of the whole file; `add_playlist` makes a playlist of given videos, once.

Verify: python -m pytest -q tests/test_given_files.py tests/test_documents.py

- [x] done

### T02: qfoto: a video that is left keeps what is its own

Files: tools/qfoto/src/qfoto/intake.py, tests/test_no_videos.py

In an import without videos, one that the library has from before counts as there already; and a sidecar that a photo and a video share stays with the video when the photo is moved.

Verify: python -m pytest -q tests/test_no_videos.py tests/test_intake.py

- [x] done

### T03: The move, as a job

Files: caixa/photos/videos.py, caixa/photos/upkeep.py, caixa/service.py, caixa/video/people.py, caixa/identities/media.py, caixa/vaults/undo.py, tests/test_photos_videos.py

What would move is said first. The step writes its plan, moves, makes the playlists, lets the videos go and has the photo library take none any more; stopped anywhere and started again, it ends the same. Who is in the videos stays who they are. The undo of an earlier import touches no moved video.

Verify: python -m pytest -q tests/test_photos_videos.py tests/test_photos_undo.py tests/test_video_undo.py tests/test_video_people.py

- [x] done

### T04: One import and one undo for photos and videos

Files: caixa/collectors/{photos,video,base}.py, caixa/vaults/importer.py, caixa/undo.py, caixa/service.py, tests/test_photos_and_videos.py

A mixed folder goes to Photos/ and Video/; so does a photo library that comes in whole. The preview and the summary name both, and one undo takes both out.

Verify: python -m pytest -q tests/test_photos_and_videos.py tests/test_photos_import.py tests/test_photos_library.py tests/test_video_import.py

- [x] done

### T05: Settings: move the videos to Video

Files: web/src/client/pages/{PhotosSection,JobsPage}.tsx, web/src/client/{api,locales}.ts, their tests

The step is offered while the photo library has videos: a look first, then the button; one that was stopped goes on.

Verify: cd web && npx vitest run --exclude 'tests/e2e*' && npx tsc --noEmit

- [x] done

## Completion report

- **Outcome:** Settings > Photos has Move the videos to Video. It first says how many videos will move and how large they are, which albums have some, how many clips of Live Photos stay, and that it cannot be undone. Then the videos move to the home videos with all that was known of them, each album that had some gets a playlist of its name, the photo library takes in no more videos, and both pages and the box follow. An import of a folder of photos and videos now sends the photos to Photos/ and the videos to Video/, says so before and after, and one undo takes both out. A whole qfoto library that comes in brings its videos the same way.
- **Files:** Caixa: caixa/photos/videos.py (new), caixa/collectors/photos.py, caixa/vaults/{importer,undo}.py, caixa/undo.py, caixa/service.py, caixa/photos/{__init__,upkeep}.py, caixa/identities/media.py, caixa/video/people.py; the window: VideosMove.tsx (new), PhotosSection, JobsPage, BoxPage, both languages. qvideo: take_in(only=), add_playlist, Video.file. qfoto: a duplicate and a shared sidecar are told right when videos are left, NO_VIDEOS for other programs. Tests: test_photos_videos, test_photos_and_videos, test_given_files, e2e-videos-move, the fixture photos_and_videos.
- **Errors:** Killed between two files, the step left the sidecar of a video in both places when it went on: a duplicate now takes what lies beside it along when it is just the same, and stays when it is not. The checker of links took the address of the video page for a place on it.
- **Verify:** Killed at 13 points of the step and started again it ended the same each time, and at every one each video was in one of the two places. Photo, video and undo tests of Caixa: 225 passed, 3 failing for the checker of links, which was corrected and passes (4). Tests of the move and of the one import: passed after the last change. Window: 355 passed, and the move from Settings in a real browser. qfoto 127 and qvideo 90 of the neighbouring tests passed. mypy: qvideo and qfoto clean, Caixa at its 41 from before.

## Review

Read through once more. An import from before this change, whose snapshot says nothing of videos, can still be undone (test added). When the step is done a second time for videos that had stayed, their albums get a second playlist with only those: accepted, as it is rare and nothing is lost. The database needed no migration.

## Notes

Append-only running log. Each entry dated.
