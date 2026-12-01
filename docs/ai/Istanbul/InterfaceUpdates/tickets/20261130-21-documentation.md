---
id: 20261130-21-documentation
title: Documentation
type: chore
priority: low
status: done
created: 2026-11-30
updated: 2026-12-01
closed: 2026-12-01
notes: ''
parent:
depends_on:
- 20261130-20-two-modes-end-to-end
subtasks: []
plan_status: done
---
## Description

Documentation: README, the box README, Collector.md, a section on adding a source (the section
contract), the testing guide and Development.md.

## Acceptance criteria

- [x] README and the box README describe the dashboard, sections, identities and the two modes.
- [x] `docs/Documentation/Collector.md` has a section on adding a source through the section contract.
- [x] The completion report's testing guide covers every ticket; Development.md records the project.

## Context

Requirements: The Requirements; earlier projects' documentation tickets.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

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
- [x] done
## Completion report

- **Outcome:**
  - **README:** a new section, "The box's pages" (the dashboard, the sidebar, identities and their
    pages, Names to match, find, data pieces, both modes, read-only, scripts off, existing
    boxes), the box in "How Caixa works", and the project in "Where the project is".
  - **The box README** a new box gets: start with `index.html`, the sidebar's sections,
    identities' pages, `.data/`, and reading from the folder versus changing in Caixa.
  - **Collector.md:** "The box's index page" becomes "The box's pages", and a new section,
    "Adding a source: the section contract", gives the `Section` fields, a sketch for photos,
    and what a section must keep to.
  - **The completion report:** `(2026-11-30) InterfaceUpdates Completion.md`, named as the
    earlier project's. It has a summary, scope, what was built, deviations, issues, known
    limitations, verification, and a testing guide covering every ticket, Safari included.
  - **Development.md:** the timeline, the project's section (what we set out to do, what was
    built, the hot fixes, D1–D15), its issues, "Where things stand", the backlog, and "Next",
    where the next project is left to the maintainer to name.
- **Files:** `README.md`, `caixa/box.py`, `docs/Documentation/Collector.md`, `Development.md`, the
  new completion report.
- **Errors:** none.
- **Verify:** `tests/test_collector_contract.py` (which makes boxes, and so their README): 33
  passed. `bora dev lint`: no issues. Every link added points at a file or heading that exists.
- **Review:** clean.

## Notes

Append-only running log. Each entry dated.
