---
id: 20261229-17-several-vaults-in-one-page
title: Several vaults in one page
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

A library's page over all of its vaults.

## Acceptance criteria

- [x] Search in one vault or in all.
- [x] The queue and shuffle never mix entertainment with home videos.
- [x] A vault taken out of the library opens by itself.

## Context

Requirements: D6; R14.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

A library is a folder with vaults in it (D6). It keeps no list by hand: the vaults are found, and one page above them shows all of them in one player. The Python side is as in qaudio. Each vault keeps its own index, search, playlists and queue, so nothing can mix.

### T01: The library, and the page above it

Files: src/qvideo/library.py, src/qvideo/index.py, src/qvideo/cli.py, tests/test_library.py

`library.vaults`, `library_of`, `has_page`, `write_page` and `write`, as in qaudio. Writing a vault's index brings the page above it up to date, when there is a second vault. The command says where the page of all vaults is.

Verify: `python -m pytest -q tests/test_library.py tests/test_index.py tests/test_cli.py`

- [x] done

### T02: Several vaults in the page

Files: page/reading.js, page/page.js, page/views.js, page/library.js, page/page.css, src/qvideo/pages.py, tests/browser/open.mjs, tests/browser/several.test.mjs

The vaults that library.js names are found, and one that is gone or of another version is told of. On the left each vault with its views and playlists, the one in view open. The first page shows each vault with a shelf; a search looks in one vault or in all. The queue and shuffle stay with their vault; a video is only put on a playlist or into the queue of its own vault. The vault that played last is read first. A vault taken out opens by itself.

Verify: `node --test tests/browser/several.test.mjs tests/browser/side.test.mjs tests/browser/queue.test.mjs tests/browser/carry.test.mjs`

- [x] done

## Completion report

- **Outcome:** Vaults side by side in a folder have one page above them, made when the second one is there and kept up to date by whichever vault changes. It shows each vault with a line of what one goes on with, watched lately or is new, else its artists or years. The left side has each vault with its own views and playlists. A search looks in one vault or in all. Each vault keeps its own queue, shuffle and playlists, so entertainment and home videos never mix; what plays goes on while the other vault is looked at. Only the vault that is looked at is read. A vault taken out of the folder opens by itself.
- **Files:** src/qvideo/library.py (new, the same as in qaudio), index.py, cli.py, pages.py; page/library.js (new), page.js, reading.js, views.js, page.css; Rules section 2; tests/test_library.py, tests/browser/several.test.mjs (new), tests/browser/open.mjs; tests/test_shared_with_qfoto.py of Caixa.
- **Errors:** Stars given in one vault could have redrawn the stars of a video playing in the other, when both had the same number; it now looks at the vault too.
- **Verify:** pytest of library, index, cli, documents, words and vault: 41 passed; the shared files in Caixa: 14 passed. Page tests: 59 passed. Browser tests: 24 (several, stars, lists, player, home), 26 (page, people, dashboard, search, artist, keys) and 14 (side, queue, carry) passed. mypy: no issues in 63 files. Looked at by day, by night and on a phone.

## Review

Clean. D6 and R14 hold. The three criteria are each a browser test: a search in one or in all; queue and shuffle only from their own vault; a vault taken out opens by itself.

## Notes

Append-only running log. Each entry dated.
