---
id: 20261229-28-the-vaults-of-videos-in-settings
title: The vaults of videos in Settings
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

Scan, rebuild and look up, as jobs.

## Acceptance criteria

- [x] Each vault is listed with its name, purpose and size.
- [x] Scan, rebuild and look up run with progress and can be stopped; looking up runs beside the others.

## Context

Requirements: D39; R20.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

What looks after vaults of audio comes into caixa/vaults, for both kinds; the audio keeps its names, its words and its tests. The window shows a card for each kind.

### T01: Scan and rebuild of a vault of videos, and what Settings is told of each

Files: caixa/vaults/upkeep.py (new), caixa/audio/upkeep.py, caixa/video/upkeep.py (new), caixa/service.py, tests/test_video_upkeep.py (new), tests/test_worker_protocol.py

video.scan and video.rebuild are jobs of one vault, with progress, which can be stopped; the pictures of new videos are made too, and the index, the pages of people and the links follow. box.status says of each vault its name, purpose, what it holds and how much room it takes.

Verify: python -m pytest -q tests/test_video_upkeep.py tests/test_audio_upkeep.py tests/test_worker_protocol.py

- [x] done

### T02: Look up artists of videos beside the other jobs

Files: caixa/vaults/__init__.py, caixa/video/__init__.py, caixa/collectors/video.py, caixa/service.py, caixa/cli.py, tests/test_video_lookup.py (new)

video.lookup is a job that runs beside the others, begins by itself after a plain folder of entertainment came in, steps aside for a job with the videos (one with the audio does not hold it up, and the other way round), and goes on when the box is opened again. Home videos are never asked about.

Verify: python -m pytest -q tests/test_video_lookup.py tests/test_audio_lookup.py

- [x] done

### T03: The vaults of videos in Settings, on the Jobs page and on the page of the box

Files: web/src/client/pages/{VaultsSection (was AudioSection),SettingsPage,JobsPage,BoxPage}.tsx, web/src/client/{api,store,locales}.ts, web/src/client/Toasts.tsx, web/tests/*

Each vault with its name, purpose, what it holds and its size; Scan, Rebuild the database and Look up artists; a vault of home videos has no button to look up. What came of each job in words, in English and in Chinese.

Verify: cd web && npx vitest run tests/video-section.test.tsx tests/audio-section.test.tsx tests/jobs-page.test.tsx tests/store.test.ts tests/locales.test.ts

- [x] done

## Completion report

- **Outcome:** Settings has a card Video beside the one for Audio. It lists each vault with its name, its purpose, what is in it and how much room it takes, and offers Scan, Rebuild the database and, for entertainment, Look up artists. They are jobs with progress that can be stopped; a scan or a rebuild also makes the pictures of new videos, and the index, the pages of people and the links follow. Artists are looked up beside the other jobs: it begins by itself after a plain folder of entertainment came in, steps aside for a job with the videos but not for one with the audio, and goes on when the box is opened again in the window. Nobody is ever asked about home videos: there is no such button for them, and the service refuses it. What did this for audio is in caixa/vaults now, for both.
- **Files:** caixa/vaults/upkeep.py (new), caixa/vaults/{__init__,kinds,importer}.py, caixa/audio/{__init__,upkeep}.py, caixa/video/__init__.py, caixa/collectors/video.py, caixa/service.py, caixa/cli.py; web/src/client/pages/{VaultsSection (was AudioSection),SettingsPage,JobsPage,BoxPage}.tsx, api.ts, store.ts, locales.ts, Toasts.tsx; tests/test_video_upkeep.py, tests/test_video_lookup.py and tests/fixtures/video_sources.py (new), tests/test_worker_protocol.py, tests/test_audio_only.py, web/tests/video-section.test.tsx (new) and others
- **Errors:** The check that no words of the window are unused had failed since the import of videos (20261229-23), because it did not know the words for videos; its rule knows them now. QVideo-b3 was recorded: the import command says nothing of looking up, and running an import again waits for it. It is so for audio too and was left as it is.
- **Verify:** tests/test_video_upkeep.py 8, tests/test_video_lookup.py 6, tests/test_audio_upkeep.py 6 and tests/test_audio_lookup.py 10 passed, those of audio without a change; box, undo, import, served, artists, reset, command line and worker protocol passed. The window: 348 tests, and in the browser the vaults of both in Settings. Its types are clean; the type check of Caixa has 41 findings as before.

## Review

Clean. Both acceptance criteria are met and tested. The audio shows its size too, as it is one card for both.

## Notes

Append-only running log. Each entry dated.
