---
id: 20261227-07-drag-songs-onto-a-playlist
title: Drag songs onto a playlist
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

Asked for by the maintainer on 2026-12-27: adding songs to a playlist takes several clicks through menus. Songs of any list are to be dragged onto a playlist on the left.

## Acceptance criteria

- [x] A song of any list is dragged onto a playlist on the left and is on it then; when several are chosen and one of them is dragged, all of them go
- [x] While songs are dragged, a small label says what is carried, and the playlist beneath the pointer is marked; one that keeps itself up to date takes none, and looks so
- [x] While songs are dragged there is a place for a new playlist on the left, also when there is none yet; dropped there, only its name is asked for
- [x] Let go anywhere else, or Escape: nothing happens. A drag never plays, chooses a link or marks text
- [x] On a playlist's own page, dragging within the list still changes the order, and onto another playlist on the left adds to that
- [x] It works from the folder and with the service, and in a library also from a search of all vaults; the menu stays for keys and touch

## Context

R14 of the Requirements. `list.js`, `rows.js` (`hold`), `lists.js` (`add`), `page.js` (`addToList`, `makeList`).

## Implementation plan

Status: done
Current task: 

### T01: Songs that are carried

- [x] T01
- **Files:** `page/carry.js`, `page/rows.js`, `page/list.js`, `page/page.js`, `page/page.css`, `pages.py`, `tests/browser/carry.test.mjs`
- **Verify:** `node --test tests/browser/carry.test.mjs tests/browser/lists.test.mjs tests/browser/queue.test.mjs`
- [x] done
## Completion report

- **Outcome:** Songs of any list are dragged onto a playlist on the left: the one that is held, or all that are chosen. While they are carried a small label says what they are, the playlist beneath is marked, and there is a place for a new playlist. A playlist that keeps itself up to date takes none; Escape gives up. On its own page a playlist is put in order as before.
- **Files:** `page/carry.js` (new), `page/rows.js` (`hold`), `page/list.js`, `page/page.js` (`bring`), `page/page.css`, `page/views.js`, `pages.py`, `tests/browser/carry.test.mjs`, README, Rules section 12, Requirements R14.
- **Errors:** none
- **Verify:** `carry` (8 tests: one and several, held by a link, refused, given up, a new playlist, within a playlist, from a search of all vaults, many playlists, with the service), `lists`, `queue`, `several`, `served` and `page` tests passed.

## Review

2026-12-27: clean. What is on a playlist already is not put there twice by dragging; the menu still can. Tried in Chromium only.

## Notes

Append-only running log. Each entry dated.
