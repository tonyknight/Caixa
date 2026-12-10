---
id: 20261210-05-filing-pictures-and-videos
title: "Filing pictures and videos"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: [20261210-03-the-shape-and-the-facebook-reader, 20261210-04-the-instagram-reader]
subtasks: []
---

## Description

Filing pictures and videos (R3): the date (D7, always the post's), name and folder (D8), JPEG
conversion, `DateTimeOriginal` and GPS written inside, one copy per SHA-256, Timeline, Videos,
thumbnails in `.data/social/`, shared out to workers. `caixa doctor` names exiftool and pillow-heif.

## Acceptance criteria

- [ ] Each picture is filed once at `Social/<Platform>/Photos/<Album>/(YYYY-MM-DD) HH-MM-SS.<ext>` (videos `Social/<Platform>/Videos/`), same-second names numbered; album folders named as the platform shows them, safe on every file system, clashes told apart by year.
- [ ] The date is the post's (the earliest post, when several); a picture in no post takes its `creation_timestamp`; it is written as `DateTimeOriginal`, replacing any in the file.
- [ ] GPS written when the export has it; no IP address written anywhere.
- [ ] HEIC, PNG and WebP become JPEG (quality 85) and only the JPEG is kept; JPEG, GIF, AVIF kept as they are; videos get their date where exiftool can write it.
- [ ] The same picture in a post and an album is one file; filing again changes nothing.
- [ ] Thumbnails (about 480 px JPEG) in `.data/social/`, written only when missing or changed.
- [ ] Work shared out with `caixa.parallel.in_parallel` to the Workers setting; moves and database writes on one thread.
- [ ] Without exiftool or HEIC support: filed anyway, the gap reported, completed by importing again later. `caixa doctor` lists both.

## Context

R3, D6–D8. `tools/chattr/src/chattr/filing.py` (`_to_jpeg`, `_date_jpeg`: to be made public or wrapped), `caixa/parallel.py`, `caixa/diagnostics.py`.

## Subtasks

See the implementation plan.

## Implementation plan

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
