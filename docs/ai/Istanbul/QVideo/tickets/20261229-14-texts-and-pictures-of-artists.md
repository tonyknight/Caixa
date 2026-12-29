---
id: 20261229-14-texts-and-pictures-of-artists
title: Texts and pictures of artists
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

Looking up artists as qaudio does: the right one, or none.

## Acceptance criteria

- [x] The right text and picture for every artist who can be told apart, and none for two who share a name.
- [x] `about.md` and the owner's own picture are never replaced.
- [x] Nothing is ever asked for a vault of home videos.

## Context

Requirements: D18; R8.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

As in qaudio, for artists alone: videos have no albums, so who somebody is is told by a number in the file, by the page the owner names, or by the songs that are here. With two of one name whom the songs do not tell apart, nobody is taken. A vault of home videos asks nobody.

### T01: Who an artist is

Files: src/qvideo/lookup/*, tests/made_up_sources.py, test_asking.py, test_who.py, test_lookup.py

Ask MusicBrainz about each artist, and each guest on ten videos or more: found, several together, nobody, or for the owner to choose. What was found is kept in .qvideo/found, so that nothing is asked twice; it can be stopped, and goes on. purpose.look_up of home videos is empty: no question leaves the computer.

Verify: python -m pytest -q tests/test_asking.py tests/test_who.py tests/test_lookup.py

- [x] done

### T02: Texts and pictures in the vault

Files: src/qvideo/about.py, facts.py, describe.py, portraits.py, data/templates/artist.*, scan.py, importer.py, rebuild.py, tests/test_about.py, test_describe.py, test_texts.py

about.md and artist.jpg in the folder of the artist, or in .qvideo/about. What the owner wrote, changed or took away stays so; their own picture is never replaced.

Verify: python -m pytest -q tests/test_about.py tests/test_describe.py tests/test_texts.py

- [x] done

### T03: On the page of the artist

Files: src/qvideo/index.py, page/about.js, store.js, views.js, page.css, tests/browser/about.test.mjs

The text, the facts and the credit, folded when long; the picture in the circle everywhere.

Verify: node --test tests/browser/about.test.mjs

- [x] done

### T04: The command

Files: src/qvideo/cli.py, telling.py, lookup/missing.py, tests/test_missing.py, tests/test_lookup.py

qvideo lookup, --again, --check, --missing; by itself after an import and a scan, beside the making of the stills; look_up: off.

Verify: python -m pytest -q tests/test_missing.py tests/test_lookup.py tests/test_cli.py

- [x] done

## Completion report

- **Outcome:** Artists of a vault for entertainment are looked up by their songs and their name; who is right gets about.md and artist.jpg, shown on their page; who has a namesake waits for the owner (qvideo lookup --check); nothing is ever asked for home videos.
- **Files:** src/qvideo/lookup/, about.py, facts.py, describe.py, data/templates/; page/about.js and the page around it; index, scan, importer, rebuild, telling, cli; Rules 15 and 16; tests.
- **Errors:** The search left out a leading The, so that an other name was not found; put right in musicbrainz.py. A look-up after an import did not count the files written meanwhile; put right.
- **Verify:** python -m pytest -q tests: 535 passed; mypy clean; page tests 58 passed; browser tests 52 passed.

## Review

Clean. The page was looked at by day, by night and on a phone. A given text or picture of the owner is never replaced (test_what_the_owner_did_stays).

## Notes

Append-only running log. Each entry dated.
