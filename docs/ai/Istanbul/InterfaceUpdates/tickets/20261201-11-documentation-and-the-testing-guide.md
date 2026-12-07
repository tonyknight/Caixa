---
id: 20261201-11-documentation-and-the-testing-guide
title: Documentation and the testing guide
type: feature
priority: medium
status: done
plan_status: done
created: 2026-12-01
updated: 2026-12-02
closed: 2026-12-02
notes: ''
parent:
depends_on:
- 20261201-10-read-only-and-both-modes-end-to-end
subtasks: []
---
## Description

Once every gate is approved, document what was built: README, the box README a new box gets,
`docs/Documentation/Collector.md` (the pages, and how a new source joins through the hooks),
Development.md, and the completion report with its testing guide.

## Acceptance criteria

- [x] Written only after the maintainer approved every gate; describes what the screenshots show.
- [x] Collector.md explains how a new source adds its sidebar entry, dashboard card and identity links.
- [x] The completion report's testing guide covers every ticket of the project, Safari included.
- [x] Development.md records the project, including *What went wrong* from the briefing.

## Context

The briefing's *What went wrong*; R16. No screen changes here, so no gate; the maintainer reads the
documents before the project closes.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

Written after every gate was approved (2026-12-02); it describes what the approved screenshots show and what the code does today. No full-suite run is made for the numbers (the maintainer decides when to run it): the documents say which suites were run.

### T01: The documents: README, the box README, Collector.md, Development.md
Files: `README.md`, `caixa/box.py` (the box's README), `docs/Documentation/Collector.md`, `Development.md`
Verify: `python -m pytest -q tests/test_service_box.py tests/test_repository_hygiene.py`
- [x] done

### T02: The completion report with its testing guide
Files: `docs/ai/Istanbul/InterfaceUpdates/(2026-12-02) InterfaceUpdates Completion.md`
Verify: `bora dev lint Istanbul/InterfaceUpdates`
- [x] done

## Completion report

- **Outcome:** README (the table and "The box's pages"), the box README a new box gets, `docs/Documentation/Collector.md` (the index, `.data/`, find, Names to match, identity and PDF pages, the three modes, and *How a source joins the pages*), Development.md (timeline, the project with *What went wrong*, issues, patterns, where things stand, next) and the project's completion report with its testing guide, Safari first.
- **Files:** `README.md`, `Development.md`, `docs/Documentation/Collector.md`, `caixa/box.py`, `docs/ai/Istanbul/InterfaceUpdates/(2026-12-02) InterfaceUpdates Completion.md`, `tools/chattr/src/chattr/pages.py` (the overview docstring).
- **Errors:** none.
- **Verify:** `tests/test_service_box.py` and `tests/test_repository_hygiene.py` pass; `bora dev lint` clean. Test counts in Development.md say plainly that the full suite was not run.
- **UI review gate:** none (no screen changes); the maintainer reads the documents before the project closes.

## Notes

Append-only running log. Each entry dated.

### 2026-12-02
Written after every gate was approved (2026-12-02). For the maintainer to read before the project closes.
