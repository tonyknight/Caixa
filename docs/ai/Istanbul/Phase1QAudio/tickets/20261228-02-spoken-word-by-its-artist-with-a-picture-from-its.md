---
id: 20261228-02-spoken-word-by-its-artist-with-a-picture-from-its
title: Spoken word by its artist, with a picture from its files
type: feature
priority: medium
status: done
created: 2026-12-28
updated: 2026-12-28
closed: 2026-12-28
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

Asked for by the maintainer: old radio and other spoken word is ordered by the artist in its tags first, then by date or year,
then by title. A show's folder has the artist's name, and a show's icon is a picture from one of its own files. Until now the
album came before the artist, and an icon had to be put there or looked up.

## Acceptance criteria

- [x] In a vault for spoken word the show is the artist's name, before the album's artist, the show's own tag and the album.
- [x] Names that say nothing (Old Time Radio, OTR, Various Artists, Unknown Artist) are passed over.
- [x] A file without any such tag belongs to the show in its own name, else to the one its folder is called after.
- [x] Episodes stand by show, date and title; those without a date come last.
- [x] A file lies in the folder of its own year, whatever year the album has that it came in.
- [x] Each show has the picture that most of its files have, and so have its episodes without one. A `show.jpg` goes first.
- [x] No picture is fetched for a show whose files have one.
- [x] A scan reads the files of a spoken word vault again once. Those of a music vault are not read again.

## Context

`tags.py` (`show`), `episodes.py`, `covers.py`, `filing.py`, `page/store.js`; D17 of the Requirements (changed with this ticket)
and D18: a scan moves nothing that is filed already.

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: The artist first, and a picture from the files

- Files: `tools/qaudio/src/qaudio/{tags,episodes,reading,importer,scan,rows,sound,filing,covers,describe,index}.py`,
  `lookup/{wanted,missing}.py`, `page/store.js`, their tests, the Rules, the Schema, the README, D17.
- Verify: `python -m pytest -q` and `node --test tests/page/*.test.mjs tests/browser/*.test.mjs` in `tools/qaudio`

- [x] T01
- [x] done

## Completion report

- **Outcome:** Spoken word is grouped by the artist in its tags, then by date and title, and each show has the picture most of its files have.
- **Files:** qaudio's reader of tags, filing, covers, look-ups and page; their tests; Rules, Schema, README; D17.
- **Errors:** Found while looking at a made-up vault: an episode was filed under the year of the album it came in, not its own. Put right here with a test.
- **Verify:** qaudio: 692 tests, 126 browser tests and 76 page tests pass, and mypy finds nothing. Caixa's audio tests: 74 pass, 1 fails (Phase1-QaudioIntegration-b3, in the backlog).

## Review

2026-12-28, in session. No critical or important findings. Minor: files that are filed already are not moved to the artist's folder by a scan (D18); the page groups them rightly.

## Notes

Append-only running log. Each entry dated.
