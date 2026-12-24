---
id: 20261224-05-the-speed-trial
title: The speed trial
type: spike
priority: high
status: in-progress
created: 2026-12-24
updated: 2026-12-24
closed:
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

- [ ] The measurements of R4 are a test that can be run again, and its results are written on this ticket.
- [ ] Small thumbnails of at least two sizes and qualities are compared for speed, sharpness on a high-resolution screen, and space.
- [ ] Each tuning step is noted with what it gained.
- [ ] The targets in R4 and the thumbnail specification in the Rules are updated to what was agreed.
- [ ] The maintainer has tried it on a Mac, in Safari too, and said to go on.

## Context

R4; Rules section 7.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: The measurements, as a test that can be run again
Files: `tests/speed/measure.mjs` (first photos, a scripted scroll, thumbnails; fast and slowed six times; a table, and a failure when a target is missed), `tests/test_speed.py` (marked slow), `tests/browser/open.mjs`.
Verify: `node tools/qfoto/tests/speed/measure.mjs <the very large library>`
- [ ] done

### T02: Tuning, and the thumbnails' size
Files: whatever the measurements point at; `tests/speed/thumbnails.mjs` and `tests/speed/thumbnails.py` (sizes and qualities compared); the Requirements' R4 and the Rules' section 7 with what was found; what the maintainer should look at.
Verify: `node tools/qfoto/tests/speed/measure.mjs <the very large library>`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.

### 2026-12-24
The maintainer lifted the stop here on 2026-12-24 ("work on all the tickets… will conduct the speed test when I return"). Tickets 06, 10 and 12 no longer wait for this one; ticket 20 does.
