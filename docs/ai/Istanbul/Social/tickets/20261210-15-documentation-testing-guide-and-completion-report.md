---
id: 20261210-15-documentation-testing-guide-and-completion-report
title: Documentation, testing guide and completion report
type: chore
priority: high
status: in-progress
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ''
parent:
depends_on:
- 20261210-14-every-mode-end-to-end
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

Documentation, the testing guide and the completion report (R15), then the maintainer's trial with
real Facebook and Instagram exports.

## Acceptance criteria

- [ ] README, the box README, `docs/Documentation/Collector.md` (the social importers, how a platform joins), Development.md updated.
- [ ] A testing guide for the maintainer's real exports (what to import, what to look at, what to report).
- [ ] The completion report assembled (`bora dev report`).

## Context

R15. Earlier projects' completion reports and testing guides.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

### T01: The documentation
Files: `docs/Documentation/Collector.md` (a section *Facebook and Instagram posts*: how to export, what is kept and left out, where the files go, importing again, people, the pages; *How a source joins the pages*: `sources`, the tree of links, `post` and `album` in find, a group of `page_links` naming its source), `README.md` (the sources table, the table of where the project is, ExifTool's row, the box's pages), `Development.md` (the timeline, the project, its issues, where things stand, next).
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_repository_hygiene.py tests/test_service_box.py` and `bora dev lint Istanbul/Social`
- [x] done

### T02: The completion report and the testing guide
Files: `docs/ai/Istanbul/Social/(2026-12-10) Social Completion.md` (assembled by `bora dev report build` from the tickets' completion reports, then a guide for trying it with the maintainer's real exports: what to import, what to look at, what to report, Safari first).
Verify: `bora dev lint Istanbul/Social`
- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
