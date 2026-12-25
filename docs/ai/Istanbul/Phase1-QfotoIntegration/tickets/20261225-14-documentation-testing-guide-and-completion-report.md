---
id: 20261225-14-documentation-testing-guide-and-completion-report
title: Documentation, testing guide and completion report
type: feature
priority: medium
status: in-progress
created: 2026-12-25
updated: 2026-12-25
closed:
notes: ''
parent:
depends_on:
- 20261225-13-every-mode-end-to-end
subtasks: []
---
## Description

What the owner, an heir and a contributor need to read.

## Acceptance criteria

- [ ] Caixa's README and `Development.md`, and qfoto's guide for other programs, are up to date.
- [ ] A testing guide for the maintainer's own photos.
- [ ] The project verify command has run once, and the completion report is written.

## Context

Requirements: R13.

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T01

### T01: The documentation

A chapter on photos for the owner, what other parts say of them, and the story of the project.

**Files:** `docs/Documentation/Collector.md`, `README.md`, `Development.md`, the briefing

**Verify:** `pytest -q tests/test_repository_hygiene.py tests/test_service_box.py`, `bora dev lint Istanbul/Phase1-QfotoIntegration`

- [x] done

### T02: What the full run found

Three lists of what Caixa has, brought up to date; and photo jobs wait a moment for a library that something else has for
a moment (a rename, a change to an album), where an import gave up.

**Files:** `caixa/photos/__init__.py`, `caixa/collectors/photos.py`, `caixa/photos/upkeep.py`, `tests/test_photos_upkeep.py`, `tests/test_photos_names.py`, `tests/test_worker_protocol.py`, `tests/test_perf_migrations.py`

**Verify:** `pytest -q tests/test_photos_upkeep.py tests/test_photos_names.py tests/test_worker_protocol.py tests/test_perf_migrations.py`

- [x] done

### T03: The project's checks, the completion report and the testing guide

The project verify command once; the report assembled from the tickets, with a guide for trying it with real photos.

**Files:** `docs/ai/Istanbul/Phase1-QfotoIntegration/(2026-12-25) Phase1-QfotoIntegration Completion.md`

**Verify:** the project verify command of the Requirements

- [ ] done

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
