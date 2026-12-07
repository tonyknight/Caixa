---
id: 20261207-02-a-new-look-clears-the-old-results
title: A new look clears the old results
type: feature
priority: medium
status: done
created: 2026-12-07
updated: 2026-12-07
closed: 2026-12-07
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

When a folder is fed to step 1 and a new look starts, step 2 still showed the results of an earlier run. Reported by the maintainer, 2026-12-08.

## Acceptance criteria

- [ ] Starting a look empties step 2 at once (what was found, the ticks, the names typed, what was said, the Update the pages offer) and says it is looking; the old results are not read or shown meanwhile
- [ ] When the look ends, whatever its outcome (done, cancelled or failed part way), step 2 shows what that look found for that folder only
- [ ] A look that could not start leaves step 2 as it was
- [ ] Everything the section reads or does (status, proposals, hand-off, start over) is for the folder last looked at, not the newest scanned

## Context

`web/src/client/pages/LeftoversSection.tsx` (tickets 20261206-05 and 20261207-01): the section read `library.status` and `library.proposals` for the newest scanned folder and kept its own ticks and names across runs.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: the section remembers the folder it is showing (the one last looked at; none yet means the newest scanned) and sends it with every read and action. When a look is accepted by the worker, the section empties everything of the earlier run, notes that a look is running (nothing is read and a line says what is happening), and when the job ends, however it ends, reads what that look found. A look the worker refuses changes nothing.

### T01: a look starts from nothing
Files: `web/src/client/pages/LeftoversSection.tsx`, `web/src/client/locales.ts`, `web/tests/leftovers-section.test.tsx`, `caixa/data/web`
Verify: `cd web && npx vitest run tests/leftovers-section.test.tsx tests/e2e-library.test.ts`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** Starting a look now empties step 2 at once, when the worker has accepted it: what was found, the ticks, the names typed, what was said and the Update the pages offer all go, and a line says Caixa is looking; nothing of an earlier run is read or shown while it runs. When the look ends, however it ends (done, cancelled or failed part way), step 2 shows what that look found, for that folder only. A look the worker refuses (a folder that is not one) leaves the page as it was. Every read and action in the section (status, proposals, hand-off, start over) now names the folder last looked at, where it used to take the newest scanned, which is what let an old folder's results show.
- **Files:** `web/src/client/pages/LeftoversSection.tsx`, `web/src/client/locales.ts`, `caixa/data/web`, `web/tests/leftovers-section.test.tsx`
- **Errors:** none. Only the front end changed, so the Python suite was not re-run in full: the tests that check the built window, the web server and the protocol passed (54), and the whole web suite passed (401, including the real-browser tests).
- **Verify:** `cd web && npx vitest run` (401 passed).

## Notes

Append-only running log. Each entry dated.
