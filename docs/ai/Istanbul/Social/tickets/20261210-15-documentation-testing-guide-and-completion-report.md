---
id: 20261210-15-documentation-testing-guide-and-completion-report
title: Documentation, testing guide and completion report
type: chore
priority: high
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Documentation, completion report, real-export testing guide
parent:
depends_on:
- 20261210-14-every-mode-end-to-end
subtasks: []
plan_status: done
---
## Description

Documentation, the testing guide and the completion report (R15), then the maintainer's trial with
real Facebook and Instagram exports.

## Acceptance criteria

- [x] README, the box README, `docs/Documentation/Collector.md` (the social importers, how a platform joins), Development.md updated.
- [x] A testing guide for the maintainer's real exports (what to import, what to look at, what to report).
- [x] The completion report assembled (`bora dev report`).

## Context

R15. Earlier projects' completion reports and testing guides.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

### T01: The documentation
Files: `docs/Documentation/Collector.md` (a section *Facebook and Instagram posts*: how to export, what is kept and left out, where the files go, importing again, people, the pages; *How a source joins the pages*: `sources`, the tree of links, `post` and `album` in find, a group of `page_links` naming its source), `README.md` (the sources table, the table of where the project is, ExifTool's row, the box's pages), `Development.md` (the timeline, the project, its issues, where things stand, next).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_repository_hygiene.py tests/test_service_box.py` and `bora dev lint Istanbul/Social`
- [x] done

### T02: The completion report and the testing guide
Files: `docs/ai/Istanbul/Social/(2026-12-10) Social Completion.md` (assembled by `bora dev report build` from the tickets' completion reports, then a guide for trying it with the maintainer's real exports: what to import, what to look at, what to report, Safari first).
Verify: `bora dev lint Istanbul/Social`
- [x] done

## Completion report

- **Outcome:** `docs/Documentation/Collector.md` has a *Facebook and Instagram posts* section and an updated *How a source joins the pages*. README has the new sources row, the Social row of where the project is, ExifTool's new role and the box's pages. Development.md has the timeline, the project and what it taught, where things stand and next. The project's completion report is assembled from the tickets, with a guide for trying it on the maintainer's real exports, Safari first.
- **Files:** `README.md`, `Development.md`, `docs/Documentation/Collector.md`, `docs/ai/Istanbul/Social/(2026-12-10) Social Completion.md`.
- **Errors:** None. Development.md has no section for `Istanbul/PDF-Maintenance` (2026-12-05 to 07); that is outside this project and is left as it was.
- **Verify:** `tests/test_repository_hygiene.py tests/test_service_box.py`: 28 passed; `bora dev lint Istanbul/Social`: clean.

## Review

2026-12-10, in session. **Verdict: clean.** Documentation only; every claim in it is one the tickets' tests or screenshots showed.

## Notes

Append-only running log. Each entry dated.
