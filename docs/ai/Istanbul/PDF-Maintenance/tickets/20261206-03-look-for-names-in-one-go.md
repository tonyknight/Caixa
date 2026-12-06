---
id: 20261206-03-look-for-names-in-one-go
title: Look for names in one go
type: feature
priority: medium
status: done
created: 2026-12-06
updated: 2026-12-06
closed: 2026-12-06
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

`library.look` scans a folder and proposes names for its leftovers in one job; proposals are grouped `ready`, `partial` or `none`; the PDF's own properties join the evidence, weakly. Requirements R21, R22, D8.

## Acceptance criteria

- [ ] One job scans, then proposes with the Workers setting, the chosen model and OCR for scans
- [ ] `library.proposals` gives each proposal a group (`ready`: date and author; `partial`; `none`)
- [ ] An Author property naming an identity counts as an author; a creation date is used only when nothing else gives one, is labelled, and is never confident
- [ ] Command and protocol list

## Context

Requirements R16-R24 and D5-D9 (amended 2026-12-06); the plan approved 2026-12-06; the tickets 20261205-01 to 09 it builds on.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: `propose.compose` takes the PDF's properties (`author`, `created`) as the weakest evidence: an Author property counts only when it names an identity of the box and only after the name and the model; a creation date is used only when nothing else gives a date, is labelled "when the PDF was made", and caps the confidence at 0.6 so it is never "confident" (0.9). Each proposal's `parts` says where its date and author came from. `analyze.look` scans a folder and then analyses it as one run (the scan's counts come with the result); looking again after files were renamed by hand finds them ready and proposes only for what still has none. `library.proposals` gives each proposal a `group` (`ready`: a date and an author; `partial`: one; `none`: neither), takes a `group` filter and counts the groups of the folder. Service `library.look` (job), command `caixa library look` and `proposals --group`.

### T01: property evidence
Files: `caixa/library/propose.py`, `caixa/library/analyze.py`, `tests/test_library_propose.py`, `tests/test_library_analyze.py`
Verify: `python -m pytest tests/test_library_propose.py tests/test_library_analyze.py -q`
- [ ] todo
- [x] done
### T02: look, the groups, command, protocol
Files: `caixa/library/analyze.py`, `caixa/library/store.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_library_analyze.py`, `tests/test_worker_protocol.py`, `tests/test_library_import.py` (the R14 guard lists the new method)
Verify: `python -m pytest tests/test_library_analyze.py tests/test_worker_protocol.py tests/test_library_import.py -q`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `propose.compose` takes the PDF's properties as the weakest evidence: an Author property counts only when it names an identity of the box and after the name and the model; a creation date is used only when nothing else gives a date, is labelled as when the PDF was made, and caps the confidence at 0.6 (never 'confident', 0.9); each proposal says where its date and author came from. `analyze.look` scans and proposes as one run; `library.proposals` gives each proposal a group (ready, partial, none) and counts them. Service `library.look` (job), commands `caixa library look` and `proposals --group`.
- **Files:** `caixa/library/propose.py`, `analyze.py`, `store.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_library_propose.py`, `tests/test_library_analyze.py`, `tests/test_library_import.py`, `tests/test_worker_protocol.py`
- **Errors:** two pinned tests were updated because the new rules require it: the proposals' counts now carry `groups`, and the R14 guard now lists `library.look`, `library.handoff` and `maintenance.groups` (it exists to fail when a method has no command)
- **Verify:** `python -m pytest tests/test_library_propose.py tests/test_library_analyze.py -q`; full suites green at close

## Notes

Append-only running log. Each entry dated.
