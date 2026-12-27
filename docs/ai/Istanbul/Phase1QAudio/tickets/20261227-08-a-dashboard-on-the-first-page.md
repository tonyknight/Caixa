---
id: 20261227-08-a-dashboard-on-the-first-page
title: A dashboard on the first page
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

Asked for by the maintainer on 2026-12-27: the first page shows artists and what was played lately, which is good, but no dashboard as there is for the other kinds of things in Caixa: the range of years, top artists, what was played most, and so on.

## Acceptance criteria

- [x] The first page says the range of years, the decade with the most, how often anything was played (when that is known) and when something was last added
- [x] A chart has a bar for each year with how many songs are of it; pointing at a bar tells the year and the number, a click leads there, and each decade beneath is a link
- [x] Top artists, by plays when these are known, else by songs; the songs that were played most, when that is known; and top genres. For spoken word: shows, episodes, stations
- [x] What was played lately (for spoken word, what was begun) stands right beneath the figures, what is new and all artists stay on the page, at its end
- [x] It reads well by day, by night, on a narrow window, with keys and with a screen reader, and is there at once with 100,000 songs

## Context

R10 of the Requirements. `views.js` (`home`), `values.js`.

## Implementation plan

Status: done
Current task: 

### T01: What it says

- [x] T01
- **Files:** `page/values.js`, `tests/page/values.test.mjs`
- **Verify:** `node --test tests/page/values.test.mjs`
- [x] done
### T02: The dashboard

- [x] T02
- **Files:** `page/dashboard.js`, `page/views.js`, `page/list.js`, `page/page.css`, `pages.py`, `tests/browser/dashboard.test.mjs`
- **Verify:** `node --test tests/browser/dashboard.test.mjs tests/browser/browse.test.mjs tests/browser/modes.test.mjs tests/browser/access.test.mjs`
- [x] done
## Completion report

- **Outcome:** The first page is a dashboard: the range of years, how often anything was played and what never was, when something was last added, the kinds of files; what was played lately, or can be gone on with; a bar for each year; top artists, albums and genres (shows and stations for spoken word); the songs played most; then what is new, and everyone. All of it leads to what it speaks of.
- **Files:** `page/dashboard.js` (new), `page/values.js` (`top`, `spread`), `page/views.js`, `page/details.js`, `page/page.css`, `pages.py`, `tests/browser/dashboard.test.mjs`, `tests/page/values.test.mjs`, README, Rules section 13, Requirements R10.
- **Errors:** The bars took the style of the search bar at first, as they had its name; seen in a screenshot.
- **Verify:** All of qaudio: 649 Python tests, 119 page tests in a browser and 73 without one passed; mypy and black clean. With 100,000 songs the first page is drawn in 50 ms.

## Review

2026-12-27: clean. What was played lately stands beneath the figures, so that it is on the first screen. Tried in Chromium only.

## Notes

Append-only running log. Each entry dated.
