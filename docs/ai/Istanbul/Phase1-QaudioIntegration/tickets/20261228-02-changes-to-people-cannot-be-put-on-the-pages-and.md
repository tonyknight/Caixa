---
id: 20261228-02-changes-to-people-cannot-be-put-on-the-pages-and
title: Changes to people cannot be put on the pages, and nothing says why
type: bug
priority: high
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

Fixes backlog bug Phase1-QaudioIntegration-b1.

Reported by the maintainer on 2026-12-28, after bringing a music vault into a box with messages: Update the pages shows the bar for a second, and then the changes wait as before. The changes themselves are saved. Two faults. (1) A drawing that fails says nothing on the box's page: the bar goes back to 'changes not yet on the pages' (tools/chattr/src/chattr/templates/index.js, learnPending; pages.pending in caixa/service.py). (2) The first thing a drawing does is to ask what the vaults hold, and whatever goes wrong there ends it. Replayed with a box of messages and a vault: it draws with odd or missing titles, artists and dates, with a vault that is broken, gone, in use or of the earlier version; it fails, just as reported, when the Python that runs Caixa finds a qaudio older than Caixa's own, such as that of a checkout of its own: 'About' object has no attribute 'months' (since 20261228-01). Whether that is the cause on the maintainer's computer is not known. Suggested fix: the audio never stops a drawing; the bar says why the last update did not work; caixa doctor names a tool that is not the one of this checkout.

## Acceptance criteria

- [x] Changes to people are drawn whatever is wrong with the audio, and with a qaudio older than Caixa's
- [x] When an update does not work, the bar on the box's page says why, until one works or something else is changed
- [x] `caixa doctor` names a tool that is not the one that came with this Caixa, and the command that puts it right

## Context

D15 to D17 of the Requirements, 20261227-07, 20261228-01. `caixa/audio/pages.py` (`about`, `sources`), `caixa/audio/find.py`, `caixa/service.py` (`pages.pending`), `caixa/requirements.py` (`report`), Chattr's `index.js` (the bar).

## Subtasks

None.

## Implementation plan

Status: done
Current task: 

### T01: The audio never stops a drawing, and one that fails says why

- [x] T01
- **Files:** `caixa/audio/pages.py`, `caixa/audio/find.py`, `caixa/service.py`, `caixa/requirements.py`, `tools/chattr/src/chattr/templates/index.js`, `tests/test_audio_pages.py`, `tests/test_batched_pages.py`, `tests/test_dependencies.py`, `web/tests/box-scripts.test.ts`, `docs/Documentation/Collector.md`
- **Verify:** `python -m pytest -q tests/test_audio_pages.py tests/test_batched_pages.py tests/test_dependencies.py`; in `web`, `pnpm exec vitest run tests/box-scripts.test.ts tests/e2e-categories.test.ts`
- [x] done

## Completion report

- **Outcome:** Whatever is wrong with the audio, the changes to people are drawn; with a qaudio older than Caixa's the card Audio has no graph. When an update does not work, the bar on the box's page and the line at the foot say why. `caixa doctor` names a tool that is not the one of this Caixa, and the command that puts it right.
- **Files:** `caixa/audio/pages.py`, `caixa/audio/find.py`, `caixa/service.py` (`pages.pending` has `failed`), `caixa/requirements.py`, Chattr's `index.js`, their tests, Collector.md.
- **Errors:** Found on the way, and older than this project: when a job ended while the page was asking for the list of jobs, the late answer brought it back, and the bar stayed at Redrawing the pages until the page was loaded again. Put right here, as the bar could not say why an update had failed.
- **Verify:** The maintainer's steps replayed with the qaudio of the day before: failed as reported before, drawn now. The audio, dashboard, people, doctor, photo and social tests (178), Chattr's page tests (248), and `box-scripts`, `e2e-categories`, `e2e-people`, `e2e-audio` and `e2e-big` (33) passed; mypy as before; a failed update looked at in the browser. Which cause it was on the maintainer's computer is still to be heard.

## Review

2026-12-28: clean.

## Notes

Append-only running log. Each entry dated.

### 2026-12-28
The cause on the maintainer's computer was neither of the two replayed here: the contacts file chosen in Settings had been moved (Phase1-QaudioIntegration-b2, ticket 20261228-03). The bar, which now says why, showed it.
