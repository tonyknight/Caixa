---
id: 20261206-02-summary-trials
title: Summary trials
type: feature
priority: medium
status: done
created: 2026-12-06
updated: 2026-12-06
closed: 2026-12-06
notes: ''
parent:
depends_on:
- 20261206-01-per-identity-counts-and-honest-estimates
subtasks: []
plan_status: done
---
## Description

Summaries are a trial first: `documents.summaries.try` reads at most 100 chosen documents with the model chosen for the run and keeps the results in a private trial store; `documents.summaries.keep` saves only the summary of the rows kept; advisory reading stops writing type and category. Requirements R19, R20, D5, D6.

## Acceptance criteria

- [ ] A trial writes nothing to the master and stores no page text
- [ ] `keep` changes only `summary` and `summary_model` (a snapshot of every other field, tag, link and path is unchanged), without asking the model again
- [ ] The provider (Apple Intelligence or the local endpoint) is chosen per trial, and a second trial can cover the same documents
- [ ] Each trial reports how often the model's date and author agree with the name
- [ ] Uses the Workers setting; time-boxed and cancellable; commands and protocol list

## Context

Requirements R16-R24 and D5-D9 (amended 2026-12-06); the plan approved 2026-12-06; the tickets 20261205-01 to 09 it builds on.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task: 

Design: `caixa/documents/trials.py` keeps trials in a private sidecar (`.caixa/work/documents/trials.sqlite`): a trial (provider, model, time, status) and its rows (summary, the model's own date and author only when their quotes were found on the page, whether each agrees with the name, seconds, error, kept). `run_trial(box, item_ids, provider, model, progress, limits)` asks the model chosen for the run (settings with `summaries.provider` and the endpoint's `summaries.model` overridden for it; a model on the internet is refused as in every reading) for at most 100 documents, with the Workers setting through `in_parallel`, and writes nothing to the master. No trial is made when no model can be used; five failures in a row end one. `keep(box, trial, item_ids)` adds only `summary` and `summary_model`, from the stored words, asking nobody. The advisory reading (`caixa documents enrich --advisory`) stops writing type and category (D5). Service `documents.summaries.try` (job; documents named, or the first 100 of chosen identities that have no summary), `.trials` (read) and `.keep` (the pages are redrawn or marked pending as other edits do), commands `summary-try`, `summary-trials`, `summary-keep`.

### T01: the trial store, the run and keep
Files: `caixa/documents/trials.py` (new), `caixa/documents/enrich.py` (advisory writes no type or category), `tests/test_documents_trials.py` (new), `tests/test_documents_advisory.py` (the pinned type and category, changed with the maintainer's D5)
Verify: `python -m pytest tests/test_documents_trials.py tests/test_documents_advisory.py -q`
- [ ] todo
- [x] done
### T02: service, commands, protocol
Files: `caixa/service.py`, `caixa/cli.py`, `tests/test_documents_trials.py`, `tests/test_worker_protocol.py`
Verify: `python -m pytest tests/test_documents_trials.py tests/test_worker_protocol.py -q`
- [ ] todo
- [x] done
## Completion report

- **Outcome:** `caixa/documents/trials.py`: a private sidecar of trials (provider, model, rows with the summary, the model's own date and author when their quotes were found on the page, agreement with the name, error, kept); `run_trial` asks the model chosen for the run (Apple Intelligence or the endpoint, with the endpoint's model overridable) for at most 100 documents with the Workers setting and writes nothing to the documents; `keep` adds only `summary` and `summary_model` from the stored words, asking nobody. The advisory reading no longer writes a type or a category (D5). Service `documents.summaries.try` (job), `.trials`, `.keep`; commands `summary-try`, `summary-trials`, `summary-keep`.
- **Files:** `caixa/documents/trials.py` (new), `caixa/documents/enrich.py`, `caixa/service.py`, `caixa/cli.py`, `tests/test_documents_trials.py` (new), `tests/test_documents_advisory.py`, `tests/test_worker_protocol.py`
- **Errors:** a test pinned by the earlier ticket 03 expected the advisory reading to record a type and a category; that was changed (and its docstring) because the maintainer's decision D5 says a summary only; disclosed here
- **Verify:** `python -m pytest tests/test_documents_trials.py tests/test_documents_advisory.py tests/test_worker_protocol.py -q`; full suites green at close

## Notes

Append-only running log. Each entry dated.
