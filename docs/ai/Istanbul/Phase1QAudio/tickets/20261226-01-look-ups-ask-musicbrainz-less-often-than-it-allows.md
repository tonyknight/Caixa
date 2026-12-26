---
id: 20261226-01-look-ups-ask-musicbrainz-less-often-than-it-allows
title: Look-ups ask MusicBrainz less often than it allows
type: bug
priority: medium
status: in-progress
created: 2026-12-26
updated: 2026-12-26
closed:
notes: ''
parent:
depends_on: []
subtasks: []
current_task: T03
plan_status: in-progress
---
## Description

Fixes backlog bug Phase1QAudio-b1.

Reported by the maintainer on 2026-12-26 with a vault of over 700 artists: the look-up is very slow and the computer idles. MusicBrainz allows one question a second for each address (https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting), so its part cannot use more processors. But qaudio waits for each answer before it asks the next, so slow answers slow it down further. Measured with made-up answers of 2 seconds: one question each 2.0 s, 6 s an artist, 70 minutes for 700; with four under way at once and still at least 1.05 s between their starts: 38 minutes. And an artist whose name others have too costs a question or more for each of them (4 of one name: 6 questions in place of 3). Files: tools/qaudio/src/qaudio/lookup/asking.py (at_once=1 for MusicBrainz), lookup/__init__.py (one thread asks it), lookup/who.py. Suggested fix: several questions to MusicBrainz under way at once, their starts still 1.05 s apart; for a name that several have, one search with the titles of the albums here in place of reading every candidate's albums; and texts and pictures put on the page while it goes on, not only at its end.

## Acceptance criteria

- [ ] MusicBrainz is still asked once a second at most, and its slow answers no longer make that less
- [ ] A short outage of MusicBrainz is waited out as long as before
- [ ] A name that three or more have costs one question for all of them, wherever that tells who it is; the same rule as before decides who it is (D25)
- [ ] What was found comes onto the page while the look-up goes on, at most once a minute, and nothing found meanwhile is lost

## Context

D23 to D27 and R9 of the Requirements stand as they are. Rules, sections 14 and 15.

## Implementation plan

Status: in-progress
Current task: T03

### T01: Several questions to MusicBrainz under way, their starts a second apart

- [ ] T01
- **Files:** `tools/qaudio/src/qaudio/lookup/asking.py`, `lookup/__init__.py`, `tests/test_asking.py`, `tests/test_lookup.py`
- **Verify:** `python -m pytest tests/test_asking.py tests/test_lookup.py`
- [x] done
### T02: One question for all who have one name

- [ ] T02
- **Files:** `lookup/musicbrainz.py`, `lookup/who.py`, `tests/made_up_sources.py`, `tests/test_matching.py`
- **Verify:** `python -m pytest tests/test_matching.py`
- [x] done
### T03: Texts and pictures on the page while it goes on

- [ ] T03
- **Files:** `lookup/__init__.py`, `cli.py`, `commands.py`, `tests/test_lookup.py`, `README.md`, `docs/`
- **Verify:** `python -m pytest tests/test_lookup.py tests/test_describe.py tests/test_documents.py`, then qaudio's whole suite

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
