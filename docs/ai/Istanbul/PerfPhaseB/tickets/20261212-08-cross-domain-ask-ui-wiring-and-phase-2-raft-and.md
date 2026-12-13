---
id: 20261212-08-cross-domain-ask-ui-wiring-and-phase-2-raft-and
title: "Cross-domain Ask, UI wiring, and Phase 2 RAFT and eval hooks"
type: feature
priority: medium
status: todo
created: 2026-12-12
updated: 2026-12-12
closed:
notes: "Execution gated until Phase 1.5+ collectors land"
parent:
depends_on:
- 20261212-07-unified-cross-domain-hybrid-retriever-and
subtasks: []
---

## Description

Extend `Ask` (`caixa/documents/ask.py`) to retrieve and deterministically verify `[n]` citations across all 7 domains, add domain-diversity selection and 1-hop `item_links` graph expansion, implement privacy-safe Phase 2 RAFT hard-negative dataset/eval helpers (`caixa/retrieval/raft.py`), and wire web/CLI index controls (`caixa/service.py`, `caixa/cli.py`, `web/src/`, `caixa/data/web/`) (Requirements R7, R8).

## Acceptance criteria

- [ ] `ask.py` retrieves across permitted domains with optional domain-diversity caps and 1-hop `item_links` context expansion, refusing answers whose `[n]` citations fail locator checks across PDFs (`page`), Messages/Mail (`#m-<id>`), Social, Photos, Videos (`start_ms..end_ms`), or Obsidian headings.
- [ ] `caixa/retrieval/raft.py` exports grounded `(question, top_k_with_hard_negatives, verified_citation_answer)` dataset records exclusively from `privacy != 'private'` chunks using the identical live hybrid retriever.
- [ ] `service.py`, `cli.py`, `web.py` RPCs, and `web/src/` expose cross-domain search/Ask filters and index rebuild/sync status, with `caixa/data/web/` rebuilt cleanly (`pnpm --dir web run build && pnpm --dir web test` passing).

## Context

- Requirements: R7, R8, *Key flows #5*, *README.md Part 2*.
- Files: `caixa/documents/ask.py`, `caixa/retrieval/raft.py`, `caixa/service.py`, `caixa/cli.py`, `web/src/`, `caixa/data/web/*`, `tests/test_perf_retrieval_ask_raft.py`.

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
