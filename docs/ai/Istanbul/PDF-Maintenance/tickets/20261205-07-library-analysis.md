---
id: 20261205-07-library-analysis
title: "Library analysis"
type: feature
priority: medium
status: todo
created: 2026-12-05
updated: 2026-12-05
closed:
notes: ""
parent:
depends_on: [20261205-05-library-scan, 20261205-06-the-proposal-reader]
subtasks: []
---

## Description

`library.analyze`: a time-boxed job that, for each leftover, inspects it, reads its text (OCR into the sidecar only), gathers evidence, optionally asks the local model, verifies quotes, and stores a proposed name `(date) Subject (Author) [Tags]` with evidence and a confidence. Applies nothing. Requirement R10.

## Acceptance criteria

- [ ] Each leftover gets a proposal with evidence (source, quote, page), a confidence by Caixa's rule, and a state `proposed`
- [ ] The library file is never changed; scans are OCR'd into the sidecar only
- [ ] The model is optional, local only, and its quotes are verified on the page they cite
- [ ] Time-boxed like R2 (`max_minutes`, `max_documents`), resumable, cancellable
- [ ] No page text in logs; `library.analyze` and `caixa library analyze` in the protocol list

## Context

Requirements R10; `enrich.read`, `verify_quote`, `ocr._read_broken`, `evidence.text_dates`, ticket 06's reader, ticket 02's time boxes.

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
