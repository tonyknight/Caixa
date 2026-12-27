---
id: 20261227-11-looking-up-beside-the-other-jobs
title: "Looking up, beside the other jobs"
type: feature
priority: medium
status: todo
created: 2026-12-27
updated: 2026-12-27
closed:
notes: ""
parent:
depends_on: [20261227-04-a-plain-folder-of-audio-becomes-a-vault, 20261227-10-the-vaults-in-settings]
subtasks: []
---

## Description

Artists and albums are looked up in a job that does not hold the others up.

## Acceptance criteria

- [ ] After a plain folder came in, looking up begins by itself, unless the vault's setting is off
- [ ] Other imports run meanwhile, and only what would disturb it waits or is refused, with the reason
- [ ] It has progress, can be stopped, and goes on from there the next time
- [ ] Settings has **Look up artists and albums** for each vault
- [ ] Without a network it says so, and nothing else fails

## Context

Of the Requirements: D12, D22. The risk about a job beside the others.

## Implementation plan

Status: approved
Current task: T01

### T01: A second lane

- [ ] T01
- **Files:** `caixa/service.py`, `caixa/jobs.py`, `caixa/audio/upkeep.py`, `tests/test_audio_lookup.py`
- **Verify:** `python -m pytest -q tests/test_audio_lookup.py tests/test_jobs.py`

### T02: On the screen

- [ ] T02
- **Files:** `web/src/client/pages/AudioSection.tsx`, `JobsPage.tsx`, `locales.ts`, `web/tests/audio-section.test.tsx`
- **Verify:** `pnpm --dir web exec vitest run tests/audio-section.test.tsx tests/jobs-page.test.tsx`

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
