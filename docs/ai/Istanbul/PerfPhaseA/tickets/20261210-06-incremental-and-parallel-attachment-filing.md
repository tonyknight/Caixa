---
id: 20261210-06-incremental-and-parallel-attachment-filing
title: Incremental and parallel attachment filing
type: feature
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Incremental and parallel attachment filing complete
parent:
depends_on:
- 20261210-02-additive-sqlite-indexes-and-wal-mode-across-all
subtasks: []
plan_status: done
current_task:
---
## Description

Make attachment filing incremental and parallel (Requirement R6): memoize mail image dimensions in `attachments.processing_info` so `_mail_noise()` stops opening already-measured images with Pillow on every redraw, skip disk probes for already-filed rows whose destination is unchanged, parallelize Pillow/FFmpeg/ffprobe conversions, and batch EXIF writes with a persistent `exiftool -stay_open` session.

## Acceptance criteria

- [x] `_mail_noise()` caches `{"w", "h"}` inside `attachments.processing_info` and performs 0 `PIL.Image.open()` calls on subsequent publishes for already-measured images.
- [x] `file_attachments()` skips `_locate()`, `.glob()`, and collision probes for already-filed attachments whose target path hasn't changed, while still moving/refiling correctly after person rename/merge.
- [x] New Pillow/FFmpeg/ffprobe conversions execute concurrently up to `workers` (with serial DB/file placement), and EXIF `DateTimeOriginal` writes on existing-EXIF JPEGs reuse one `_ExifToolSession` (`-stay_open True`) with guaranteed cleanup.

## Context

- Requirements: R6.
- Files: `tools/chattr/src/chattr/filing.py`, `tools/chattr/src/chattr/commands.py`, `caixa/collectors/chattr.py`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task:

### T01: Memoize _mail_noise() image dimensions and fast-skip stationary attachments
Files: `tools/chattr/src/chattr/filing.py`, `tools/chattr/tests/test_filing.py`.
Notes: Pre-index staging directories via `_index_staging` (2-level `os.scandir`) replacing repeated `.glob()` calls. Load `row["_info"]` before `_mail_noise()`, cache `{"w", "h"}` in `attachments.processing_info` and skip `PIL.Image.open()` when already recorded (preserve `w`/`h` across dropped/signature updates). Add `_is_stationary()` check so already-filed unchanged attachments register `taken`/`homes`/`home_rows` directly without `_locate()`, `.glob()`, or `_free_name()` collision probes, while preserving rename/merge/recovery/audio-upgrade paths.
Verify: `(cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_filing.py tests/test_attachment_pipeline.py tests/test_attachment_services.py)`
- [x] done

### T02: Parallel media conversions and persistent _ExifToolSession (-stay_open True)
Files: `tools/chattr/src/chattr/filing.py`, `tools/chattr/src/chattr/commands.py`, `caixa/collectors/chattr.py`, `tools/chattr/tests/test_filing.py`.
Notes: Add `workers: int = 1` to `file_attachments()` (passed from `commands.publish()`). Add lazy `_ExifToolSession` context manager (`exiftool -stay_open True -@ -`, guaranteed `-stay_open False`/wait/kill cleanup) and pass into `_date_jpeg()` so existing-EXIF undated JPEGs share 1 `exiftool` process. Run new image/audio conversions (`_to_jpeg`, `_transcode`, `_date_jpeg`) concurrently across up to `workers` threads on staged/spare files while keeping `_move()`, `taken`, `_free_name()`, `_record()`, and `db.commit()` serial on the main thread.
Verify: `(cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_filing.py tests/test_attachment_pipeline.py tests/test_attachment_services.py tests/test_commands.py) && .venv/bin/python -m mypy --python-version 3.12 tools/chattr/src/chattr/filing.py tools/chattr/src/chattr/commands.py`
- [x] done

## Completion report

- **Outcome:** Memoized mail image dimensions (`w`, `h`) in `attachments.processing_info` inside `_mail_noise()`, added `_index_staging` two-level `os.scandir` staging lookup and `_is_stationary()` fast-skip for unchanged already-filed & shared rows, parallelized image/audio conversions up to `workers` threads via `ThreadPoolExecutor` while keeping DB and file placement serial, and introduced a lazy persistent `_ExifToolSession` (`-stay_open True`) for batching existing-EXIF JPEG dating.
- **Files:** `tools/chattr/src/chattr/{filing,commands}.py`, `tools/chattr/tests/test_filing.py`.
- **Errors:** None (`filing.py` and `commands.py` report `0` mypy errors; `caixa` holds at `41 errors in 16 files`). Note: `tests/test_social_filing.py` (`14 passed, 1 failed`) hits a pre-existing `PATH="/usr/bin:/bin"` test bug invoking `/opt/homebrew/bin/exiftool` on line 149 (unrelated to `chattr.filing`).
- **Verify:** T01 (`72 passed`, `0` mypy errors), T02 (`test_filing.py`, `test_attachment_pipeline.py`, `test_attachment_services.py`, `test_commands.py` -> `81 passed in 6.68s`, `0` mypy errors across `filing.py` and `commands.py`).
- **Review:** Clean (diff scoped strictly to R6, zero `caixa` imports in `tools/chattr/src/`).

## Notes

Append-only running log. Each entry dated.

### 2026-12-10
Completed T01: _mail_noise dimension caching, staging os.scandir pre-index, and stationary attachment fast-skip (72 passed, 0 mypy errors).

### 2026-12-10
Completed T02 & review clean: concurrent media conversions with workers + persistent _ExifToolSession (81 passed, 0 mypy errors).
