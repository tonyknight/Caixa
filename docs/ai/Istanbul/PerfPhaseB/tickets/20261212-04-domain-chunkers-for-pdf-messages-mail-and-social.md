---
id: 20261212-04-domain-chunkers-for-pdf-messages-mail-and-social
title: "Domain chunkers for PDF, Messages, Mail, and Social"
type: feature
priority: high
status: todo
created: 2026-12-12
updated: 2026-12-12
closed:
notes: "Execution gated until Phase 1.5+ collectors land"
parent:
depends_on:
- 20261212-02-derived-index-sqlite-schema-watermarks-and-read
subtasks: []
---

## Description

Implement pluggable domain chunkers (`caixa/retrieval/chunkers.py`) for the domains already in `working`: PDFs (adapting `passages.py`), Messages (`D5`), Mail, and Social (Requirements R4, D5).

## Acceptance criteria

- [ ] Pluggable chunker registry normalizes `(domain, primary_item_id, item_ids, session_key, ts_start, ts_end, privacy, latitude, longitude, place_text, title, locator_json, text, people, tags, links)` records cleanly.
- [ ] PDF chunker matches existing `passages.py` behavior (`page`, `start..end` locators) plus author/category/tag metadata.
- [ ] Messages chunker groups per `(collector, conversation)` within the same local calendar day using a 60-minute inactivity threshold and ~1,500-char split with 2-message overlap, indexing `body`, `transcript`, and `translation` together while recording exact constituent `item_ids` and opening `#m-<id>` anchor.
- [ ] Mail and Social chunkers produce self-contained email/post chunks with headers, place/GPS metadata, tagged people, and stable citation locators.

## Context

- Requirements: R4, D5, *Key flows*.
- Files: `caixa/retrieval/chunkers.py`, `tests/test_perf_retrieval_chunkers.py`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
