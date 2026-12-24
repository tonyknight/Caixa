---
id: 20261224-19-every-mode-end-to-end
title: Every mode, end to end
type: feature
priority: medium
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ''
parent:
depends_on:
- 20261224-11-scan-and-rebuild
- 20261224-14-the-metadata-panel-and-the-detail-view
- 20261224-15-smart-albums-and-albums
- 20261224-16-the-map
- 20261224-17-serving-and-making-albums
- 20261224-18-what-caixa-will-use
subtasks: []
---
## Description

From a folder of made-up photos to the finished gallery, in every way it can be opened, and the speed
targets once more.

## Acceptance criteria

- [ ] Import, scan and the whole gallery, from the folder and served, in light and dark, with no error and no request to anywhere else.
- [ ] Everything can be done by keyboard, with the focus always visible, and named for a screen reader.
- [ ] It fits a small laptop's width.
- [ ] Without scripts, `index.html` says what the folder is, how it is arranged and where the database is.
- [ ] All speed targets are met at 200,000 photos.
- [ ] Each acceptance criterion in the Requirements is matched to a passing test, listed here.

## Context

R15, and all acceptance criteria.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task:

The gallery as every reader meets it: from the folder and served, light and dark, on a small laptop, and
by keyboard and screen reader alone; then the whole list of acceptance criteria, each with its test.

### T01: For the keyboard and the screen reader

Files: `tests/browser/access.test.mjs`, `src/qfoto/gallery/*.js`, `gallery.css`

In every view, light and dark: each control has a name and a role, text stands out enough (4.5 to 1, or
3 to 1 when large; controls and the focus 3 to 1), the focus is always seen, and Tab goes through the
page in its order without being caught. The whole of a visit is done with the keys alone. An outside
checker (axe-core, not added to the repository) is run over the same views once.

Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`

- [x] done

### T02: Every mode, end to end

Files: `tests/browser/modes.test.mjs`

From a folder of made-up photos, with the `qfoto` command: import, open, scan, open again. One walk
through all the gallery does, from the folder, served and served read-only, each in light and dark and at
the width of a small laptop and of a large screen: no error, no request to anywhere else, nothing cut off
at the side. With the network off, and with no scripts.

Verify: `node --test 'tools/qfoto/tests/gallery/*.test.mjs' 'tools/qfoto/tests/browser/*.test.mjs'`

- [x] done

### T03: Speed once more, and every acceptance criterion

Files: this ticket

The speed targets at 200,000 photos, now that everything is there. Each acceptance criterion of the
Requirements with the test that shows it, in the notes below; what has none gets one.

Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`

- [x] done

## What shows each acceptance criterion

Those of the Requirements, in their order. Python tests are in `tools/qfoto/tests/`, the gallery's in
`tests/gallery/` and `tests/browser/`.

| Acceptance criterion | Shown by |
| --- | --- |
| The small family gives exactly its folders, names and rows, in other languages and time zones | `test_intake.py`: *the family ends in the folders and names of its list*; `test_rebuild.py`: *the same library on any computer* (three languages and time zones, every row and every photo the same; new with this ticket); `test_metadata.py`: *the family's values*, *the family's dates*; `test_dates.py` |
| All 67 tags in the right columns: embedded, from XMP alone, from sidecars | `test_67_tags.py`: *each photo gives the expected rows* (one photo of each kind), *none of the 67 is overlooked* |
| Importing again adds nothing, also after an edit | `test_intake.py`: *importing again adds nothing, even after an edit* |
| After a copy the source is what it was; after a move only what the library holds is gone | `test_intake.py`: *the family ends…* (the source byte for byte), *a move takes only what the library holds*, *a duplicate of a photo edited since is left*, *an original that changes after its copy is left* |
| An import stopped at each step, then run again | `test_intake.py`: *stopped at any step and run again*, *an interruption leaves the library whole*; `test_scan.py`: *filing cut off at any step* |
| Every HEIC, RAW and TIFF a full-size upright JPEG with its metadata, the original untouched | `test_convert.py`: *every heic, raw and tiff becomes a whole upright jpeg*, *an original is never removed, even in a move*, *a marked face is in its place in the jpeg* |
| An `Undated/` photo given a date is filed, with its link and albums | `test_scan.py`: *an undated photo given a date is filed*; `link.test.mjs`: *after another program edited it*, *after it was moved* |
| Deleted database, `rebuild`: the same dump, albums and links | `test_rebuild.py`: *the database made again is the same*, *the lasting name survives an edit by another program*; `test_albums.py`: *all of them are back after a rebuild*; `link.test.mjs`: *after the database was lost and made again* |
| The query's cases pass, and match a separate count | `query.test.mjs`, `search.test.mjs` (in `tests/gallery/`) with `tests/photos/queries.json`: the photos expected, by name, and in a large library each result against a count of the database |
| Every way of narrowing down finds as many as it says | `panel.test.mjs`: *each entry finds as many photos as it says, and writes the query*; `info.test.mjs`: *a value leads to the photos that share it*; `map.test.mjs`: *what the map shows can be shown as photos*; `albums.test.mjs` |
| The speed targets of R4 | `test_speed.py` and `tests/speed/measure.mjs`, at 200,000 photos; the figures are in the notes. **To be confirmed in the trial (ticket 05)** |
| The Map shows exactly the query's photos with a position | `map.test.mjs`: *the map shows the photos of the query that have a position, and says how many have none*; `marks.test.mjs` |
| `index.html` from the folder, network off: gallery, map and detail, no error, no request elsewhere | `modes.test.mjs`: *from the folder, light* and *dark* (with the network off, five sizes of screen) |
| qfoto without Caixa and Chattr | `test_cli.py`: *it runs as a module and never needs Caixa or Chattr*; `test_commands.py`: *the program uses nothing else*; all of qfoto's tests run where neither is installed |
| The mirror's dry run is a fast-forward of the qfoto repository | Ticket 20, with the workflow |

And this ticket's own:

| Acceptance criterion | Shown by |
| --- | --- |
| Every mode, light and dark, no error, no request elsewhere | `modes.test.mjs`: from the folder, served and served read-only, each light and dark; *a photo put there by hand is in the gallery after a scan, in every way* |
| By keyboard, the focus visible, named for a screen reader | `access.test.mjs`: *every control has a name*, *a screen reader meets the photos on the screen, in their order, and no others*, *all text stands out* (light, dark), *Tab goes through all of it, and the focus is always seen*, *a whole visit with the keys alone* |
| It fits a small laptop | `modes.test.mjs` at 1280 and 1024 pixels wide, and a tablet's and a phone's width; `panel.test.mjs`: *the page fits any window* |
| Without scripts | `modes.test.mjs`: *without scripts, the page says what the folder is…*; `test_index.py`: *the page explains itself without scripts* |

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.

### 2026-12-24
Speed at 200,000 photos (tests/speed/measure.mjs, the middle of three visits; milliseconds, fast / slowed six times, target in brackets): first photos 419 (1000) / 1855 (3000); longest pause while scrolling 17 (50) / 67 (150); photos after a change of the query 26 (100) / 220 (300); next photo 10 (100) / 82 (300); jump 133 (300) / 275 (900); map moves 17 (50) / 150 (150); map comes closer 17 (50) / 150 (150). The computer was about 40% slower in this run than in the one before it (first photos 379 / 1326), and the slowed figures of the map vary from 83 to 200 from one try to the next: with no graphics chip here, the browser draws on the processor.
