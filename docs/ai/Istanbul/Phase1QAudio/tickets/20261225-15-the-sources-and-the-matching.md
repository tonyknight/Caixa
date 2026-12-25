---
id: 20261225-15-the-sources-and-the-matching
title: The sources and the matching
type: feature
priority: high
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-09-names-brought-together
subtasks: []
---
## Description

Asking MusicBrainz, Wikidata, Wikipedia, Commons and Cover Art Archive, and finding the right one, or none.

## Acceptance criteria

- [x] Against made-up sources, everyone who can be told apart is found, and nobody else.
- [x] MusicBrainz is asked once a second at most; a source that is slow, refuses or is gone never stops anything.
- [x] Stopped, it goes on where it was; what was answered is kept in `found/`.
- [x] With look-ups off, nothing is asked of anyone.
- [x] A short trial with the real sources, or why it could not be made.

## Context

Requirements: D23 to D25, D27; R9.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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
- [x] done

## Completion report

- **Outcome:** After an import, a scan or a rebuild, qaudio asks about the artists, albums and shows that are new, while it also hears how loud everything is. MusicBrainz is asked by one thread, 1.05 seconds from one question to the next; Wikidata, Wikipedia and Wikimedia Commons by six, three at a time each. Who cannot be told apart is for the owner: `qaudio lookup --check`, whose answers are kept in `names.yaml`. What was answered is in `.qaudio/found/`, and is not asked again. `look_up: off` ends it.
- **Files:** `lookup/` (`asking`, `musicbrainz`, `matching`, `who`, `wikidata`, `wikipedia`, `commons`, `texts`, `found`, `wanted`, `__init__`), `answers.py` (`leave`), `cli.py`, `telling.py`; Rules (section 14), Schema; tests `made_up_sources.py`, `test_asking.py`, `test_matching.py`, `test_texts.py`, `test_lookup.py`, `conftest.py` (no test reaches the real sources).
- **Errors:** A name of an argument that was taken twice made every search for a show empty; the made-up sources, which refuse a question they do not know, showed it. Without a network the first try took 42 seconds to give up: 2 now.
- **Verify:** `pytest tests/test_asking.py tests/test_matching.py tests/test_texts.py tests/test_lookup.py tests/test_cli.py tests/test_documents.py tests/test_answers.py tests/test_bring.py tests/test_rows.py`: 78 passed; `mypy`: clean. **The trial with the real sources could not be made:** their hosts are not reachable from the computer this was written on. The fields of MusicBrainz's answers were checked against two published packages (musicbrainzngs 0.7.1, musicbrainz-api 2.1.0); those of the wikis were not checked. So the first import of a real vault is the trial.

## Review

2026-12-25. **Verdict: minors only.** Minor: untried with the real sources (see above), which stands on the list for the testing guide; someone credited often but without an album here is found only by a number in the tags or by the owner, as D25 has it, so the list to choose from may be long for composers; of an artist with more than 1,000 albums at MusicBrainz only the first 1,000 are seen.

## Notes

Append-only running log. Each entry dated.
