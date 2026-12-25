---
id: 20261225-14-documentation-testing-guide-and-completion-report
title: Documentation, testing guide and completion report
type: feature
priority: medium
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-13-every-mode-end-to-end
subtasks: []
---
## Description

What the owner, an heir and a contributor need to read.

## Acceptance criteria

- [x] Caixa's README and `Development.md`, and qfoto's guide for other programs, are up to date.
- [x] A testing guide for the maintainer's own photos.
- [x] The project verify command has run once, and the completion report is written.

## Context

Requirements: R13.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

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

- [x] done

## Completion report

- **Outcome:** *Photos and videos* is a chapter of the user's guide (`docs/Documentation/Collector.md`), and the README, `Development.md`, qfoto's guide for other programs and the briefing are up to date. The project's tests have run once as a whole; what they found is put right. The completion report has a guide for trying it with real photos.
- **Files:** `docs/Documentation/Collector.md`, `README.md`, `Development.md`, the briefing, the completion report; `caixa/photos/__init__.py` (`when_free`), `caixa/collectors/photos.py`, `caixa/photos/upkeep.py`, `caixa/service.py`; `tests/test_photos_upkeep.py`, `tests/test_photos_names.py`, `tests/test_worker_protocol.py`, `tests/test_perf_migrations.py`.
- **Errors:** The full run found four things of this project that the tickets' own tests had not. Three were tests that list what Caixa has (its calls, its database version), not brought up to date. The fourth was real: an import, scan or rebuild that began in the moment a rename or a change to an album had the library gave up at once; it now waits up to ten seconds.
- **Verify:** Python 3,478 passed, 8 failed, 75 skipped; the four of this project pass since, with 93 beside them. The other four fail without this project too (OCR is not installed here, and a PDF that is not byte for byte the same). Window 439 passed; qfoto 637, and its gallery 124; types: the same 41 older errors, none new.

## Review

2026-12-25. Reviewed T01 to T03 against R13.

- Every sentence of the chapter was checked against what the importer does; one that said more was corrected.
- Beyond the plan: photo jobs wait for a library that is in use for a moment, which the full run brought to light.
- For the maintainer: `Development.md` and the README say that the project is built and not yet merged; both need a line when it is.

**Verdict: clean.**

## Notes

Append-only running log. Each entry dated.

### 2026-12-25
Full run: 3,478 Python tests passed, 8 failed: 4 older, 4 from this project, put right and run again. Window 439, qfoto 637 and its gallery 124 passed.
