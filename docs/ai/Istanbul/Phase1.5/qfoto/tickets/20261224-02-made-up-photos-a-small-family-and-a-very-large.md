---
id: 20261224-02-made-up-photos-a-small-family-and-a-very-large
title: 'Made-up photos: a small family and a very large library'
type: feature
priority: high
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-01-a-place-of-its-own-for-qfoto
- 20261224-03-the-database-and-the-settings
subtasks: []
---
## Description

The photos every later test uses, drawn by a script: a small family of real image and video files with
every kind of metadata, and a very large library made on demand for the speed tests.

## Acceptance criteria

- [ ] The small family has JPEG, HEIC, PNG, WebP, GIF, TIFF and RAW files, and videos; what the container cannot make is said, and how it is stood in for.
- [ ] Between them they hold all 67 tags in EXIF, IPTC and XMP, sidecars, nested tags in every scheme, conflicting captions, a named face at each of the eight orientations, places with and without a position, duplicates, and full, partial, missing and impossible dates.
- [ ] An expected-results file lists each photo's folder, name and values.
- [ ] The very large library has 200,000 photos in the database's form, with thumbnails, made in a few minutes and never committed.
- [ ] The same script gives the same files every time; no real person, photo or place of a real life is in them.

## Context

R2; Schema sections 6 and 7; Rules section 10.

## Subtasks

Written with the implementation plan, when the ticket is reached.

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

### 2026-12-24
Waits for ticket 03 too: the very large library is written in the database's own form.
