---
id: 20261225-08-conversion-and-loudness
title: "Conversion and loudness"
type: feature
priority: high
status: todo
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ""
parent:
depends_on:
- 20261225-07-import-copy-move-or-where-it-lies
subtasks: []
---
## Description

What browsers cannot play becomes FLAC or AAC; every recording's loudness is measured.

## Acceptance criteria

- [ ] Every format of D12 is in the vault as its table says; FLAC has the same samples as its source.
- [ ] Tags and covers are carried over, and the source's fingerprint is kept; its original stays.
- [ ] In a folder used where it lies, what cannot be played gets a copy in `.qaudio/playable/`.
- [ ] Loudness of recordings and albums is measured after the import, and goes on where it stopped.
- [ ] Without FFmpeg, what is left out is said once.

## Context

Requirements: D5, D10, D12, D15.

## Subtasks

Written with the implementation plan, when the ticket is reached.

## Implementation plan

## Completion report

## Notes

Append-only running log. Each entry dated.
