---
id: 20261227-03-more-ways-to-a-picture-of-an-artist
title: More ways to a picture of an artist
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

An artist of whom Wikidata has no picture shows an album cover, and without one two letters. Agreed with the maintainer on 2026-12-27: first the free photo of the artist's Wikipedia article is tried, then the cover of an album that they are only a guest on or have one song on, and only then come the letters.

## Acceptance criteria

- [x] Without a picture at Wikidata, the one of the Wikipedia article is taken when it is free, at Wikimedia Commons and has a licence, with its credit
- [x] Artists and shows that were looked up before and have no picture are asked about once more by the next look-up, without asking MusicBrainz again
- [x] An artist without a photo and without an album cover of their own shows the cover of any song they are on, in lists, on their page and in the search; letters only without any

## Context

D23, D25, D29, R7 and R11 of the Requirements; Rules, section 14 and 15.

## Implementation plan

Status: done
Current task: 

### T01: The picture of the article

- [x] T01
- **Files:** `lookup/wikipedia.py`, `lookup/texts.py`, `lookup/__init__.py`, `tests/made_up_sources.py`, `tests/test_texts.py`, `tests/test_lookup.py`
- **Verify:** `python -m pytest tests/test_texts.py tests/test_lookup.py`
- [x] done
### T02: A cover of a song they are on

- [x] T02
- **Files:** `page/store.js`, `tests/page/store.test.mjs`
- **Verify:** `node --test tests/page/store.test.mjs`
- [x] done
## Completion report

- **Outcome:** Without a picture at Wikidata, the free one of the Wikipedia article is taken, with its credit, and a logo only after that. Who was looked up before and has no picture is asked about once more, without MusicBrainz. An artist without a photo and without an album cover shows the cover of any recording they are on; letters come last.
- **Files:** `tools/qaudio/src/qaudio/lookup/` (`wikipedia.py`, `wikidata.py`, `texts.py`, `__init__.py`), `cli.py`, `page/store.js`, their tests, the Rules, the Requirements
- **Errors:** None that were left.
- **Verify:** 44 tests of looking up, texts, pictures and the command, 8 of the store and 22 of the page in a browser passed; mypy clean. Not tried with the real Wikipedia.

## Review

2026-12-27, in session: clean. The licence is still asked of Wikimedia Commons for every picture (D29); a picture without one is not taken.

## Notes

Append-only running log. Each entry dated.
