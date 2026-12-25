---
id: 20261224-05-the-speed-trial
title: The speed trial
type: spike
priority: high
status: done
created: 2026-12-24
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261224-04-the-index-and-a-bare-gallery
subtasks: []
---
## Description

Measure loading, scrolling and thumbnails at 200,000 photos, fast and with the processor slowed six
times; tune; and settle the thumbnail sizes and the speed targets with the maintainer. **The work
stops here until the maintainer has looked.**

## Acceptance criteria

- [x] The measurements of R4 are a test that can be run again, and its results are written on this ticket.
- [x] Small thumbnails of at least two sizes and qualities are compared for speed, sharpness on a high-resolution screen, and space.
- [x] Each tuning step is noted with what it gained.
- [x] The targets in R4 and the thumbnail specification in the Rules are updated to what was agreed.
- [x] The maintainer has tried it on a Mac, in Safari too, and said to go on. (On a Mac, with a real library; in which browser was not said.)

## Context

R4; Rules section 7.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: The measurements, as a test that can be run again
Files: `tests/speed/measure.mjs` (first photos, a scripted scroll, thumbnails; fast and slowed six times; a table, and a failure when a target is missed), `tests/test_speed.py` (marked slow), `tests/browser/open.mjs`.
Verify: `node tools/qfoto/tests/speed/measure.mjs <the very large library>`
- [x] done

### T02: Tuning, and the thumbnails' size
Files: whatever the measurements point at; `tests/speed/thumbnails.mjs` and `tests/speed/thumbnails.py` (sizes and qualities compared); the Requirements' R4 and the Rules' section 7 with what was found; what the maintainer should look at.
Verify: `node tools/qfoto/tests/speed/measure.mjs <the very large library>`
- [x] done

### T03: The small thumbnail at 400 pixels
Files: `src/qfoto/thumbnails.py`, `src/qfoto/data/schema/1.sql`, `tests/big_library.py`, `tests/speed/thumbnails.{py,mjs}`, `tests/test_thumbnails.py`, `tests/test_intake.py`, `tests/test_big_library.py`; the Rules (section 7), the Schema, the Requirements.
The maintainer chose 400 on 2026-12-24. Version 3 of the specification: a scan draws the thumbnails of libraries made before again.
Verify: `cd tools/qfoto && PYTHONUNBUFFERED=1 python -m pytest -q tests && python -m mypy`, then `python -m pytest -m slow tests/test_speed.py`
- [x] done

## Completion report

- **Outcome:** measured with 200,000 made-up photos in Chromium in the development container, from the folder (the middle of three tries, in milliseconds):

  | | Fast | Target | Slowed six times | Target |
  |---|---|---|---|---|
  | First photos on the screen | 435 | 1000 | 1946 | 3000 |
  | Longest pause while scrolling (3,600 pixels a second) | 17 | 50 | 67 | 150 |
  | A full screen of photos after a jump far away | 150 | 300 (proposed) | 252 | 900 (proposed) |
  | Longest pause in flicks of 50,000 pixels a second | 17 | none | 167 | none |

  17 ms is one frame of a screen that draws 60 a second: nothing was missed. The last line has no target in R4: it is far beyond reading speed, and on the slowed computer it varied between 150 and 270 from run to run. The other two targets of R4 are measured when the search and the detail view exist (tickets 13 and 14).

  Small thumbnails compared, at the page's ordinary size of photos:

  | Longest side, quality | Each | 200,000 | Still blank at 12 screens a second | On a screen of twice the detail |
  |---|---|---|---|---|
  | 250 px, 0.40 (as the Rules first said) | 5 KB | 1.0 GB | 0% | visibly soft until scrolling rests |
  | 400 px, 0.55 (**chosen**) | 12 KB | 2.4 GB | 0% | hard to tell from the large one |
  | 512 px, 0.60 | 22 KB | 4.4 GB | 0% | as the large one |

  The maintainer chose 400 pixels on 2026-12-24 (T03). A library made before has its thumbnails drawn again by the next `qfoto scan`.

  **Settled:** the maintainer used qfoto on a Mac with a real library of more than 50,000 photos and found the speed acceptable (2026-12-25). The targets of R4 stand as they were.

  **How to try it:** `pip install -e "tools/qfoto[dev,raw]"`, then `python tools/qfoto/tests/big_library.py ~/qfoto-trial` (about a minute and 300 MB), then open `~/qfoto-trial/index.html`. The other sizes: `python tools/qfoto/tests/speed/thumbnails.py ~/qfoto-trial 250x40 512x60`, then `node tools/qfoto/tests/speed/thumbnails.mjs ~/qfoto-trial 250 400 512`.
- **Files:** `tests/speed/measure.mjs`, `tests/speed/thumbnails.py`, `tests/speed/thumbnails.mjs`, `tests/test_speed.py` (`pytest -m slow`; `QFOTO_BIG_LIBRARY` names a library made earlier), `src/qfoto/gallery/grid.js`.
- **Errors:** what the tuning changed, and what each step gained: thumbnails are now asked for while scrolling at any speed a person can follow (12 screens a second: from all blank to none); a few in each frame, nearest first (pauses after a change of speed); places that leave the screen are kept and used again (longest pause in flicks from about 180 to 130 ms, slowed); the browser is asked once a frame where the page is, before anything changes (scripts from 20 to 6 ms a frame, slowed); large thumbnails come two at a time and stop when the page moves. Adding photos beyond the screen more slowly gained nothing and was taken out again.
- **Verify:** `pytest -m slow tests/test_speed.py`: 1 passed; `node --test`: 13 passed.

## Review

2026-12-25, in session. **Verdict: clean.** The work was done on 2026-12-24; the ticket waited for the maintainer's own trial, and the maintainer closed it: "The speed is quite acceptable."

## Notes

Append-only running log. Each entry dated.

### 2026-12-24
The maintainer lifted the stop here on 2026-12-24 ("work on all the tickets… will conduct the speed test when I return"). Tickets 06, 10 and 12 no longer wait for this one; ticket 20 does.

### 2026-12-24
Measured and tuned; waits for the maintainer's own trial (Mac, Safari), the small thumbnail's size and the targets.

### 2026-12-24
The small thumbnail is 400 pixels now, as the maintainer chose (T03). Measured again with 200,000 photos: every target is met, fast and slowed six times (first photos 407 and 1872 ms, longest pause while scrolling 17 and 50, a jump 133 and 214, a query 27 and 166, the next photo 10 and 70, the map 17 and 133). 562 tests pass. Open: the maintainer's trial on a Mac, and the targets.

### 2026-12-25
The maintainer closed the trial: the speed is acceptable, on a Mac with a real library. In which browser was not said.
