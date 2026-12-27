---
id: 20261227-05-an-album-cover-for-artists-who-are-only-on
title: An album cover for artists who are only on compilations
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

In the maintainer's vault 1,068 of 1,380 artists without a photo are only on albums of others, mostly compilations, and are not looked up at all, as nothing told who they are. Asked for by the maintainer on 2026-12-27: these artists get an album cover, as long as it is not that of a compilation. The songs that are here tell who somebody is, and on which album of their own a song came out.

## Acceptance criteria

- [x] No artist shows the cover of a compilation: not one of the vault's albums of many artists, and not one that was looked up
- [x] An artist without a photo and without an album cover here shows the cover of an album of their own that one of their songs here is on, as MusicBrainz and the Cover Art Archive know it
- [x] Every artist is looked up. Without an album here, the titles of their songs here tell who they are, and only when that is sure; then they get their photo and text too, and a photo goes before a cover
- [x] Several artists who are credited together get the cover, and no photo or text of one of them
- [x] Who was not told before is asked about once more by the next look-up, without `--again`; nothing is asked twice after that
- [x] A cover that stands for an artist is no photo: they stay in *What's missing*, with a true reason

## Context

D23, D24, D25, R7, R9 of the Requirements; Rules, sections 14 and 15. It takes back "any recording they are on" of ticket 20261227-03.

## Implementation plan

Status: done
Current task: 

### T01: Who somebody is, by their songs

- [x] T01
- **Files:** `lookup/musicbrainz.py`, `lookup/matching.py`, `lookup/wanted.py`, `lookup/who.py`, `lookup/__init__.py`, `lookup/missing.py`, `telling.py`, `tests/made_up_sources.py`, `tests/test_songs.py`
- **Verify:** `python -m pytest tests/test_songs.py tests/test_lookup.py tests/test_missing.py`
- [x] done
### T02: The cover that stands for them

- [x] T02
- **Files:** `lookup/pictures.py`, `describe.py`, `covers.py`, `index.py`, `changes.py`, `data/schema/2.sql`, `page/store.js`, `tests/page/store.test.mjs`
- **Verify:** `python -m pytest tests/test_songs.py tests/test_schema.py tests/test_index.py`, `node --test tests/page/store.test.mjs`
- [x] done
### T03: What is written about it

- [x] T03
- **Files:** `README.md`, `docs/`, the Requirements
- **Verify:** `python -m pytest tests/test_documents.py`, then qaudio's whole suite
- [x] done
## Completion report

- **Outcome:** Every artist is looked up. Without an album here, MusicBrainz is asked in one question who recorded songs with up to three of the titles that are here; only the one of that name with these songs is taken. Who is found gets a photo and a text as others do. Who has neither a photo nor an album with a cover here gets the cover of an album of their own, never of a compilation, a soundtrack or a record of others; so do several who are credited together. The page leaves out the covers of compilations. Whoever was not told before is asked about once more. The database has version 2: `cx_name.cover`.
- **Files:** `tools/qaudio/src/qaudio/lookup/` (`who.py`, `musicbrainz.py`, `matching.py`, `wanted.py`, `pictures.py`, `missing.py`, `__init__.py`), `describe.py`, `covers.py`, `index.py`, `changes.py`, `telling.py`, `schema.py`, `data/schema/2.sql`, `page/store.js`, their tests, the README, the Rules, the Schema, the Requirements
- **Errors:** A page test of ticket 20261227-02 clicked before the page had noticed that its list was scrolled; it waits for that now.
- **Verify:** 649 Python tests, 108 of the page in a browser and 71 of its parts passed; mypy clean; compiles with Python 3.11. Not tried with the real MusicBrainz and Cover Art Archive, which cannot be reached from here.

## Review

2026-12-27, in session: clean. Limits that are known: a compilation whose tags do not call it one, and of which most songs here are by one artist, counts as an album of theirs. An album by the artist alone that is a collection stands for them only when no other album of theirs is here.

## Notes

Append-only running log. Each entry dated.
