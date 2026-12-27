---
id: 20261227-02-after-a-look-up-nothing-says-who-is-missing
title: After a look-up nothing says who is missing something, and why
type: bug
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

Fixes backlog bug Phase1QAudio-b3.

Reported by the maintainer on 2026-12-27 after a whole look-up of over 700 artists: there are no details on what it missed or why, and most artists have no photo. The end of the look-up gives numbers only. Tried on a made-up vault, an artist shows two letters because: they only have songs on albums of many artists and fewer than ten, so they are never asked about; they have single songs and no album, so they wait on To check even when MusicBrainz knows one of that name only; no album here is theirs there; MusicBrainz does not know them; it has no link to Wikidata; Wikidata has no picture; or the pictures were refused. Files: tools/qaudio/src/qaudio/telling.py, lookup/__init__.py, lookup/wanted.py, lookup/who.py. Suggested fix: a list of who has no photo or text, with the reason and what to do, on the page and by the command.

## Acceptance criteria

- [x] The end of a look-up says how many artists or shows have no photo and how many have no text, and how to see who and why
- [x] `qaudio lookup --missing <vault>` lists them by reason, with what can be done
- [x] With the service, the page has the same list, *What's missing*, with their pictures as elsewhere; photos and texts apart
- [x] Every artist or show on the page without a photo of their own is in the list once, with one true reason

## Context

D24, D25 and R9 of the Requirements; Rules, section 14. Agreed with the maintainer on 2026-12-27.

## Implementation plan

Status: done
Current task: 

### T01: Who is missing what, and why

- [x] T01
- **Files:** `lookup/missing.py`, `telling.py`, `cli.py`, `commands.py`, `tests/test_missing.py`
- **Verify:** `python -m pytest tests/test_missing.py tests/test_cli.py tests/test_commands.py`
- [x] done
### T02: The list on the page

- [x] T02
- **Files:** `changes.py`, `page/missing.js`, `page/page.js`, `page/views.js`, `page/page.css`, `page/*.html`, `tests/browser/missing.test.mjs`
- **Verify:** `node --test tests/browser/missing.test.mjs`
- [x] done
## Completion report

- **Outcome:** `qaudio lookup --missing` and, with the service, *What's missing* on the page list everyone without a photo or without a text, each once and with one reason, and what can be done about it. A look-up ends with how many there are and where to read why. Another program can ask the same.
- **Files:** `tools/qaudio/src/qaudio/lookup/missing.py`, `lookup/__init__.py`, `telling.py`, `cli.py`, `commands.py`, `changes.py`, `page/missing.js`, `page/views.js`, `page/page.js`, `page/checking.js`, `page/page.css`, `pages.py`, their tests, the README, the Rules, the document for other programs, the Requirements
- **Errors:** None that were left.
- **Verify:** 84 tests of the command, the look-up, the service and the documents, and 18 of the page in a browser passed; mypy clean.

## Review

2026-12-27, in session: clean. The reasons stand in one place (`telling.py`), so that the command and the page say the same.

## Notes

Append-only running log. Each entry dated.
