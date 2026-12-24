---
id: 20261224-11-scan-and-rebuild
title: Scan and rebuild
type: feature
priority: medium
status: done
created: 2026-12-24
updated: 2026-12-24
closed: 2026-12-24
notes: ''
parent:
depends_on:
- 20261224-10-thumbnails-video-stills-and-face-pictures
subtasks: []
---
## Description

`qfoto scan` keeps the library in step with its files, and files undated photos that have gained a
date. `qfoto rebuild` makes the database again from the files.

## Acceptance criteria

- [x] Every row of the scan table in the Rules, section 6, has a test.
- [x] A photo in `Undated/` given a date by exiftool is in its dated folder after a scan, with the same link, in the same albums; nothing else is moved.
- [x] In a folder qfoto did not make, no file is moved unless `file_undated` is on.
- [x] A second scan with nothing changed writes nothing.
- [x] With the drive missing, nothing is deleted.
- [x] `rebuild` gives the same canonical dump, and keeps the old database until the new one is complete.

## Context

R8, D8, D14; Rules section 6.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: Looking at what is there, and what became of each photo
Files: `src/qfoto/scan.py`, `src/qfoto/rows.py`, `src/qfoto/thumbnails.py`, `tests/test_scan.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

### T02: Filing undated photos that have gained a date
Files: `src/qfoto/scan.py`, `tests/test_scan.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

### T03: Rebuild, and the two commands
Files: `src/qfoto/rebuild.py`, `src/qfoto/library.py`, `src/qfoto/convert.py` and `src/qfoto/metadata.py` (what a JPEG was made from, in the file), `src/qfoto/cli.py`, the Schema 5.2, `tests/test_rebuild.py`, `tests/test_cli.py`.
Verify: `cd tools/qfoto && python -m pytest -q tests && python -m mypy`
- [x] done

## Completion report

- **Outcome:** `qfoto scan` brings a library in step with its files: edited, moved, renamed, new, missing and found again, each as in the Rules, section 6. A photo in `Undated/` that has gained a date is filed, with its sidecars, thumbnails and albums. `qfoto scan` in a folder with no library makes one of the photos there and moves none. `qfoto rebuild` makes the database again from the files; the one there was stays until the new one is complete. A lost or broken database is said in plain words, with that command.
- **Files:** `src/qfoto/scan.py`, `rebuild.py`, `library.py`, `rows.py`, `thumbnails.py`, `faces.py`, `convert.py`, `metadata.py`, `intake.py`, `cli.py`; `tests/test_scan.py`, `test_rebuild.py`, `test_intake.py`, `test_cli.py`; the Schema (2, 5.2).
- **Errors:** when the first photo of an import failed at its rows, the import's own row went with it and every later photo failed: fixed, with a test. Faces of the same size were chosen by the photo's number, so a rebuilt library could choose others: now by fingerprint.
- **Verify:** `python -m pytest -q tests`: 420 passed; `python -m mypy`: no issues; `node --test` (gallery and browser): 14 passed. A scan of 6,000 files with nothing changed takes 0.3 s.

## Review

2026-12-24, in session. **Verdict: clean, three minors.** The three tasks were written together and are one commit, as filing and rebuilding are parts of the same scan.

- *Minor:* a rebuild draws every thumbnail again, as nothing says which photo version a thumbnail was drawn from. It changes no file that comes out the same, and a scan goes on if it is stopped.
- *Minor:* photos that are missing are not in a rebuilt database, since there is no file to read.
- *Minor:* what is given back when a changed photo is no photo any more is only a message; its row stays as it was.

## Notes

Append-only running log. Each entry dated.
