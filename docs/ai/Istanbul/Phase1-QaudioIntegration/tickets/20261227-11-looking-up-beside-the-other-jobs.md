---
id: 20261227-11-looking-up-beside-the-other-jobs
title: Looking up, beside the other jobs
type: feature
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on:
- 20261227-04-a-plain-folder-of-audio-becomes-a-vault
- 20261227-10-the-vaults-in-settings
subtasks: []
plan_status: done
---
## Description

Artists and albums are looked up in a job that does not hold the others up.

## Acceptance criteria

- [x] After a plain folder came in, looking up begins by itself, unless the vault's setting is off
- [x] Other imports run meanwhile, and only what would disturb it waits or is refused, with the reason
- [x] It has progress, can be stopped, and goes on from there the next time
- [x] Settings has **Look up artists and albums** for each vault
- [x] Without a network it says so, and nothing else fails

## Context

Of the Requirements: D12, D22. The risk about a job beside the others.

## Implementation plan

Status: done
Current task: 

### T01: A second lane

- [x] T01
- **Files:** `caixa/service.py`, `caixa/jobs.py`, `caixa/audio/upkeep.py`, `tests/test_audio_lookup.py`
- **Verify:** `python -m pytest -q tests/test_audio_lookup.py tests/test_jobs.py`
- [x] done
### T02: On the screen

- [x] T02
- **Files:** `web/src/client/pages/AudioSection.tsx`, `JobsPage.tsx`, `locales.ts`, `web/tests/audio-section.test.tsx`
- **Verify:** `pnpm --dir web exec vitest run tests/audio-section.test.tsx tests/jobs-page.test.tsx`
- [x] done
## Completion report

- **Outcome:** Artists and albums are looked up in a second lane, beside the other jobs. It begins by itself after a plain folder came in, unless the vault says look_up: off, and from Settings for each vault. Other imports, an undo of them and a reset go on meanwhile. A job with the audio itself (an import, its undo, a scan, a rebuild) has the vaults to itself: looking up stops for that long and then goes on. It can be stopped; what was found stays, and the next time asks only about the rest. When Caixa is closed it goes on once the box is opened again in the window. Without a network it fails and says which source did not answer; the import stays done.
- **Files:** caixa/service.py, caixa/audio/upkeep.py, caixa/collectors/audio.py, caixa/collectors/base.py, caixa/cli.py, tests/test_audio_lookup.py, tests/test_worker_protocol.py, web AudioSection.tsx, JobsPage.tsx, Toasts.tsx, store.ts, locales.ts and their tests; tools/qaudio commands.py (About.looks_up) and its guide
- **Errors:** The list of methods in test_worker_protocol.py lacked those of tickets 3 and 6: put right. Found and left in the backlog: a failed job of the photos is announced in the words of another.
- **Verify:** test_audio_lookup.py (10, against made-up sources), test_worker_protocol.py, and the tests of the audio, jobs, progress, reset, undo and the command line passed; the web tests of the section, the jobs and the store: 69 passed; qaudio test_commands.py passed.

## Review

2026-12-27: clean. A test holds that the undo of an import takes out what was looked up for it, finished or not.

## Notes

Append-only running log. Each entry dated.

### 2026-12-27
The bug Phase1-QaudioIntegration-20261227-11-b1 is fixed, as the user asked on 2026-12-27: a failed job of the photos has words of its own, and one that was stopped gives no notice. The box is counted again after a stopped scan too, also of audio.
