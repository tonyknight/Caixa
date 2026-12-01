---
id: 20261130-21-documentation
title: Documentation
type: chore
priority: low
status: in-progress
created: 2026-11-30
updated: 2026-12-01
closed:
notes: ''
parent:
depends_on:
- 20261130-20-two-modes-end-to-end
subtasks: []
plan_status: in-progress
current_task: T04
---
## Description

Documentation: README, the box README, Collector.md, a section on adding a source (the section
contract), the testing guide and Development.md.

## Acceptance criteria

- [ ] README and the box README describe the dashboard, sections, identities and the two modes.
- [ ] `docs/Documentation/Collector.md` has a section on adding a source through the section contract.
- [ ] The completion report's testing guide covers every ticket; Development.md records the project.

## Context

Requirements: The Requirements; earlier projects' documentation tickets.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T04

### T01: README and the box README

- Files: `README.md`, `caixa/box.py` (the box README a new box gets).
- GREEN: they describe the dashboard, the sidebar's sections, identities and their pages, Names
  to match, find, the `.data/` folders, and the two modes (from disk, and through `caixa serve`,
  also read-only).
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_box.py`.
- [x] done
### T02: Collector.md: the box's pages, and adding a source

- Files: `docs/Documentation/Collector.md`.
- GREEN:
  - "The box's index page" becomes the shell (dashboard, sidebar, identities, identity pages,
    Names to match, find, both modes);
  - a new section, "Adding a source: the section contract", covers the `Section` fields, data
    pieces, roles and identities, served tools, and a worked example.
- [x] done
### T03: The completion document

- Files: new `(2026-11-30) InterfaceUpdates Completion.md` in this project, named as the earlier
  project's.
- GREEN: summary, scope, what was built, deviations, issues, known limitations, verification,
  and a testing guide covering every ticket, Safari included.
- [x] done
### T04: Development.md

- Files: `Development.md`.
- GREEN: the project's section (what we set out to do, what was built, hot fixes, decisions),
  the issues it taught us, "Where things stand", and the backlog.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
