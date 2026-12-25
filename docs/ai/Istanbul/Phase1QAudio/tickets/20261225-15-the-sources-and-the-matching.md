---
id: 20261225-15-the-sources-and-the-matching
title: The sources and the matching
type: feature
priority: high
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-09-names-brought-together
subtasks: []
---
## Description

Asking MusicBrainz, Wikidata, Wikipedia, Commons and Cover Art Archive, and finding the right one, or none.

## Acceptance criteria

- [ ] Against made-up sources, everyone who can be told apart is found, and nobody else.
- [ ] MusicBrainz is asked once a second at most; a source that is slow, refuses or is gone never stops anything.
- [ ] Stopped, it goes on where it was; what was answered is kept in `found/`.
- [ ] With look-ups off, nothing is asked of anyone.
- [ ] A short trial with the real sources, or why it could not be made.

## Context

Requirements: D23 to D25, D27; R9.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

Everything goes through one place that asks, `lookup/asking.py`: it names qaudio, keeps each source's pace, waits when asked to, and leaves a source
alone that does not answer. MusicBrainz is gone through in one line, once a second; what it says goes to several workers, which ask the others. What was
found is one JSON file for each artist, show or album in `.qaudio/found/`; one that is there is not asked for again. Nothing here touches the database.

The sources and their documentation cannot be reached from where this is written. Their fields are taken from two published packages for MusicBrainz
(musicbrainzngs 0.7.1, musicbrainz-api 2.1.0), read and not used; the others from what is generally known of MediaWiki's interface. The trial against the
real ones is the user's first import.

### T01: Asking, at each source's pace
- Files: `src/qaudio/lookup/__init__.py`, `src/qaudio/lookup/asking.py`; `tests/made_up_sources.py`, `tests/test_asking.py`, `tests/conftest.py`
- Verify: `pytest tests/test_asking.py`
- [x] done

### T02: Who is who: MusicBrainz and the matching
- Files: `src/qaudio/lookup/musicbrainz.py`, `matching.py`; `answers.py` (`leave`); `tests/test_matching.py`
- Verify: `pytest tests/test_matching.py tests/test_answers.py`
- [x] done

### T03: Texts, pictures and shows: Wikidata, Wikipedia, Commons
- Files: `src/qaudio/lookup/wikidata.py`, `wikipedia.py`, `commons.py`; `tests/test_texts.py`
- Verify: `pytest tests/test_texts.py`
- [x] done

### T04: By itself, stopped and gone on with, and turned off
- Files: `src/qaudio/lookup/__init__.py`, `found.py`, `cli.py`, `telling.py`; Rules section 14; `tests/test_lookup.py`, `tests/test_cli.py`
- Verify: `pytest tests/test_lookup.py tests/test_cli.py tests/test_documents.py`
- [ ] done

## Completion report

## Notes

Append-only running log. Each entry dated.
