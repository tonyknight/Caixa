---
id: 20261229-24-qvideo-s-page-in-caixa-s-window
title: qvideo's page in Caixa's window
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

The page served by Caixa, and what a person does in it.

## Acceptance criteria

- [x] The page plays from Caixa's window, under a policy of its own.
- [x] What is done in it is kept in the vault, and nothing when Caixa is read-only.
- [x] Databases, settings and logs are never served.

## Context

Requirements: D38; R20.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

The audio player is served by Caixa already, under qaudios own policy. The same for the page of qvideo, by one module for both. One difference: a video that no browser plays opens in this computers own player, also when Caixa is read-only, as nothing is written by that.

### T01: The players of both, at Caixa's address

Files: caixa/vaults/player.py (new, from caixa/audio/player.py), caixa/service.py, caixa/web.py, tests/test_video_served.py (new), tests/test_audio_served.py

Pages, policy, changes, types of files, read-only, and what is private.

Verify: python -m pytest -q tests/test_video_served.py tests/test_audio_served.py tests/test_web_server.py

- [x] done

### T02: It plays in a browser

Files: web/tests/e2e-video.test.ts (new), web/tests/e2e-support.ts

From Caixas address and from the folder: the page is there, a video plays, a star is kept, and nothing is refused by the policy.

Verify: cd web && npx vitest run tests/e2e-video.test.ts

- [x] done

## Completion report

- **Outcome:** Caixa serves the page of the videos at its own address, under the policy that qvideo gives it, like that of the audio: one module for both. Stars, plays, playlists, notes and pictures are kept in the vault; read-only, nothing is, but a video that no browser plays still opens in the computers own player, as that writes nothing. Databases, settings and logs are never given.
- **Files:** caixa/vaults/player.py (from caixa/audio/player.py), caixa/service.py, caixa/web.py, tests/test_video_served.py, tests/test_audio_served.py, web/tests/{e2e-video.test,e2e-support}.ts
- **Errors:** None.
- **Verify:** test_video_served: 8 passed; test_audio_served, test_photos_served: 17 passed; test_web_server: 25 passed; web/tests/e2e-video.test.ts in Chromium: 3 passed (from the folder, served, read-only); mypy 41 errors, as before.

## Review

Clean.

## Notes

Append-only running log. Each entry dated.
