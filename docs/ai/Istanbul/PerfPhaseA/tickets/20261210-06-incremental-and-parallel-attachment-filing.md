---
id: 20261210-06-incremental-and-parallel-attachment-filing
title: "Incremental and parallel attachment filing"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on:
- 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all
subtasks: []
---

## Description

Make attachment filing incremental and parallel (Requirement R6): memoize mail image dimensions in `attachments.processing_info` so `_mail_noise()` stops opening already-measured images with Pillow on every redraw, skip disk probes for already-filed rows whose destination is unchanged, parallelize Pillow/FFmpeg/ffprobe conversions, and batch EXIF writes with a persistent `exiftool -stay_open` session.

## Acceptance criteria

- [ ] `_mail_noise()` caches `{"w", "h"}` inside `attachments.processing_info` and performs 0 `PIL.Image.open()` calls on subsequent publishes for already-measured images.
- [ ] `file_attachments()` skips `_locate()`, `.glob()`, and collision probes for already-filed attachments whose target path hasn't changed, while still moving/refiling correctly after person rename/merge.
- [ ] New Pillow/FFmpeg/ffprobe conversions execute concurrently up to `workers` (with serial DB/file placement), and EXIF `DateTimeOriginal` writes on existing-EXIF JPEGs reuse one `_ExifToolSession` (`-stay_open True`) with guaranteed cleanup.

## Context

- Requirements: R6.
- Files: `tools/chattr/src/chattr/filing.py`, `tools/chattr/src/chattr/commands.py`, `caixa/collectors/chattr.py`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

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
