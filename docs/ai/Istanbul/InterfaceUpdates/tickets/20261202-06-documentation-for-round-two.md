---
id: 20261202-06-documentation-for-round-two
title: Documentation for round two
type: feature
priority: medium
status: done
plan_status: done
created: 2026-12-02
updated: 2026-12-02
closed: 2026-12-02
notes: ''
parent:
depends_on:
- 20261202-04-the-pdf-page-as-the-documents-view
- 20261202-05-names-to-match-match-all-that-have-a-suggestion
subtasks: []
---
## Description

After every round-two gate is approved: README, `docs/Documentation/Collector.md` (the identity list, the PDF page as the documents view, how a source's names are matched), Development.md and an addendum to the completion report with its testing guide.

## Acceptance criteria

- [ ] Written only after the maintainer approved every round-two gate; describes what the screenshots show.
- [ ] Collector.md says that every source's names are matched the same way, and how a new source passes its identities with no messages and its found names.
- [ ] The testing guide covers tickets 17 to 21, the clean-up included, and the full suite run.
- [ ] Development.md records round two (what the maintainer saw live, and what changed).

## Context

R17, R18. No screen changes, so no gate; the maintainer reads the documents before the project closes.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: Collector.md, README.md, Development.md and the completion report's addendum
Files: `docs/Documentation/Collector.md`, `README.md`, `Development.md`, `docs/ai/Istanbul/InterfaceUpdates/(2026-12-02) InterfaceUpdates Completion.md`
Verify: `PYTHONUNBUFFERED=1 python -m pytest -q -p no:randomly tests/test_repository_hygiene.py` and the full suites named in the addendum
- [x] done

## Completion report

- **Outcome:** Collector.md says every source's names are matched the same way and how a source passes its identities with no messages and its found names (`extra_people`, `identity_documents`); it describes the PDF page as the documents view, Match all that have a suggestion and the clean-up. Development.md records round two; the completion report has an addendum with its testing guide (tickets 01 to 05, the clean-up included) and the full suite runs.
- **Files:** `docs/Documentation/Collector.md`, `README.md`, `Development.md`, the completion report.
- **Errors:** None.
- **Verify:** Python 2,368 passed and browser 326 passed (full runs, 2026-12-02).
- **UI review gate:** None (no screen changes).

## Notes

Append-only running log. Each entry dated.

### 2026-12-02
Written after every other round-two ticket closed. The maintainer removed the gates, so it describes the behaviour the tests check, not screenshots.
