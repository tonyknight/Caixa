---
id: 20261227-06-how-many-there-are-on-the-left
title: How many there are, on the left
type: feature
priority: medium
status: done
created: 2026-12-27
updated: 2026-12-27
closed: 2026-12-27
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Asked for by the maintainer on 2026-12-27: every grouping on the left says how many it holds, and every playlist how many songs are on it, as a label in an orange like that of the maintainer's other programs (#E98D3C).

## Acceptance criteria

- [x] Beside artists, albums, songs, genres, decades, years and playlists (shows, years, episodes, stations, playlists for spoken word) stands how many there are, in orange, by day and by night, and easy to read in both
- [x] Beside every playlist stands how many of its songs are here; one that keeps itself up to date counts what its search finds now
- [x] The number follows when songs are added to a playlist or taken off it, and when a playlist is made or deleted
- [x] A long name of a playlist is cut, and its number is not; a screen reader says the name and the number

## Context

R10 of the Requirements. `page.js` (`sideOf`, `showLists`, `countWho`, `markSide`), `values.js`.

## Implementation plan

Status: done
Current task: 

### T01: The numbers beside the names

- [x] T01
- **Files:** `page/page.js`, `page/values.js`, `page/page.css`, `tests/page/counts.test.mjs`, `tests/browser/side.test.mjs`
- **Verify:** `node --test tests/page/counts.test.mjs tests/browser/side.test.mjs`
- [x] done
## Completion report

- **Outcome:** Beside every way in on the left stands how many there are, and beside every playlist how many songs are on it, in an orange label (#e98d3c, dark figures on it) by day and by night. A playlist that keeps itself up to date counts what its search finds now.
- **Files:** `page/values.js` (`howMany`), `page/lists.js` (`count`), `page/page.js`, `page/page.css`, `tests/browser/side.test.mjs`, the tests that read the left panel, README, Requirements R10.
- **Errors:** The first name for the labels was taken already by the count of what was heard; found by the page tests. Phase1QAudio-b4 was found and recorded: a playlist whose search cannot be read leaves the Playlists page empty.
- **Verify:** `side`, `lists`, `browse`, `several`, `shows`, `modes`, `access`, `served`, `missing`, `photo` and `years` tests passed; looked at by day and by night.

## Review

2026-12-27: clean. Contrast is checked by `access.test.mjs` in both modes.

## Notes

Append-only running log. Each entry dated.
