---
id: 20261227-01-pictures-are-fetched-three-at-a-time-and
title: Pictures are fetched three at a time, and Wikimedia allows two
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

Fixes backlog bug Phase1QAudio-b2.

Found on 2026-12-27 while looking into the maintainer's report that most artists have no photo. Wikimedia's robot policy allows two downloads at once from upload.wikimedia.org and 25 Mbit/s in all, and one question at a time to its wikis (https://wikitech.wikimedia.org/wiki/Robot_policy, read through a search only); it answers 429 beyond that. qaudio fetches pictures three at a time and asks each wiki three questions at a time. After three failures in a row the pictures are left alone until the next run, so a short refusal can leave hundreds of artists without one. Whether this happened in the maintainer's run is not known. Files: tools/qaudio/src/qaudio/lookup/asking.py. Suggested fix: two at once for pictures, one for each wiki, and more patience before pictures are given up.

## Acceptance criteria

- [x] Pictures come two at a time at most; Wikidata, Wikipedia and Wikimedia Commons are asked one question at a time, all three together
- [x] Pictures are asked for in a width that Wikimedia serves (1,280)
- [x] After an answer of 429 without a time to wait, qaudio waits five seconds or more; six pictures in a row have to fail before the rest are left to the next look-up
- [x] Pictures that are left are fetched by the next look-up, as before

## Context

D23 and R9 of the Requirements. Wikimedia's robot policy (https://wikitech.wikimedia.org/wiki/Robot_policy), its rate limits (https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits) and its widths (https://www.mediawiki.org/wiki/Common_thumbnail_sizes): all read through a search only.

## Implementation plan

Status: done
Current task: 

### T01: Wikimedia's limits

- [x] T01
- **Files:** `lookup/asking.py`, `lookup/commons.py`, `tests/test_asking.py`, `tests/made_up_sources.py`
- **Verify:** `python -m pytest tests/test_asking.py tests/test_lookup.py`
- [x] done
## Completion report

- **Outcome:** Wikidata, Wikipedia and Wikimedia Commons are asked one question at a time, all three together, and pictures come two at a time. Being told that it was too much, qaudio waits five seconds and longer. Six pictures have to fail in a row before the rest wait for the next look-up, and one that is refused no longer ends all of them.
- **Files:** `tools/qaudio/src/qaudio/lookup/asking.py`, `lookup/commons.py`, `tests/test_asking.py`, `tests/test_lookup.py`, the Rules, the Requirements
- **Errors:** One test of the page depended on how fast the made-up sources answer; it says so itself now.
- **Verify:** 43 tests of asking, looking up and texts passed, three times; mypy clean. Not tried with the real Wikimedia, whose rules were read through a search only.

## Review

2026-12-27, in session: clean. One refused picture ended all of them before; found and put right with this ticket, as it is the same fault.

## Notes

Append-only running log. Each entry dated.
