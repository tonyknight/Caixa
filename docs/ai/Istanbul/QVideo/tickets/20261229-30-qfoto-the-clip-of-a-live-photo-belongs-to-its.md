---
id: 20261229-30-qfoto-the-clip-of-a-live-photo-belongs-to-its
title: 'qfoto: the clip of a Live Photo belongs to its photo'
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

The clip is tied to its photo and no longer counted as a video.

## Acceptance criteria

- [x] A clip is tied to its photo by the mark that the phone wrote into both, else by the second rule of D41; in doubt it is a video.
- [x] The photo has a small sign in the gallery and plays its clip when asked.
- [x] A clip is not counted as a video.

## Context

Requirements: D41; R22.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

A clip stays a row of `cx_photo` of the kind video, so that scans, sidecars, undo and rebuild go on as they are; a new column says whose clip it is. What the gallery shows and what is counted leaves such rows out while their photo is there. The mark (Apple's content identifier) was tried first: it survives the conversion of a HEIC to a JPEG, so the photos of libraries made before have it too. Those libraries are not read again whole: only their videos, and the photos taken within four seconds of a short one.

### T01: What a photo and a clip say of each other

Files: `src/qfoto/data/schema/4.sql`, `schema.py`, `exiftool.py`, `metadata.py`, `rows.py`, `tests/test_live.py`, `tests/photo_family.py`, `docs/(2026-12-24) qfoto Schema.md`

Version 4 of the database: the mark, the length of a video, whose clip it is, and whether both have been looked for. The reader fills them in for all that comes in from now on.

Verify: `python -m pytest -q tests/test_live.py tests/test_schema.py tests/test_metadata.py`

- [x] done

### T02: Which video is whose clip

Files: `src/qfoto/live.py`, `intake.py`, `scan.py`, `rebuild.py`, `keeping.py`, `thumbnails.py`

By the mark; else by one name in one folder, four seconds apart at most, and no longer than four seconds. An import takes the photos first and then the videos, so that the photo is known when its clip comes. What only the name said is kept in `.qfoto/data/clips.json` for a rebuild. Older libraries learn it at the next import or scan.

Verify: `python -m pytest -q tests/test_live.py tests/test_intake.py tests/test_scan.py tests/test_rebuild.py tests/test_keeping.py`

- [x] done

### T03: The sign, the clip, and the counts

Files: `src/qfoto/index.py`, `commands.py`, `cli.py`, `gallery/{store,grid,detail,about,gallery}.js`, `gallery/gallery.css`, `caixa/collectors/photos.py`, `docs/`, `README.md`, tests

The photo has a small sign, and a button (and the key L) that plays its clip in its place. Clips are in no list and no count; `About` says how many there are, and the summary of an import too, in Caixa as well.

Verify: `python -m pytest -q tests/test_commands.py tests/test_index.py tests/test_cli.py`; `node --test tests/gallery/*.test.mjs tests/browser/detail.test.mjs tests/browser/grid.test.mjs`; `python -m mypy`

- [x] done

## Completion report

- **Outcome:** The clip of a Live Photo belongs to its photo. It is known by the mark the phone wrote into both (which a conversion of a HEIC to JPEG keeps), else by one name in one folder, at most four seconds apart, and no more than four seconds long; in doubt it is a video. The photo has a small sign, and a button and the key L play the clip in its place. A clip is in no list and no count; the summary of an import says how many there are, in Caixa too. An import takes photos first and then videos, so that the photo is known when its clip comes. A library made before learns its clips at the next import or scan by reading only its videos and the photos taken about when a short one was. When it is only looked at, an older library is read through a copy in memory that is brought up to date, and its file stays as it is.
- **Files:** tools/qfoto: live.py and data/schema/4.sql (new), intake, scan, rebuild, keeping, thumbnails, index, commands, cli, database, exiftool, metadata, rows, schema, the gallery, README, Rules, Schema, the guide for other programs; caixa/collectors/photos.py; the twins of Rules and Schema in Phase1.5/qfoto; tests/test_live.py (new) and changed tests
- **Errors:** The first version made a picture for a clip at an import and none at a rebuild, so that the two databases differed: a clip has none now, as it is seen as its photo. A tie that only the name said would have been lost by a rebuild: those are kept in .qfoto/data/clips.json.
- **Verify:** qfoto: test_live 24, and all of test_commands, intake, rebuild, keeping, scan, index, cli (191 together), 67_tags, documents, schema, serve, thumbnails, albums, people, metadata, interview (246 together) passed; page tests and grid, panel, serve in a browser 63, detail and info 14 passed; mypy clean. Caixa: all 95 tests about photos passed, and test_photos_import 11 with the new one; mypy 41 as before. Looked at the sign and a playing clip in light and dark.

## Review

Clean. All three criteria are met and tested. Tried on made-up files only, as the Requirements say under Risks. In a library filed by date, a pair that lost its mark before it came in cannot be found any more unless its folder is imported again: its first name is not known. This is said in the Rules by what the second rule needs.

## Notes

Append-only running log. Each entry dated.
