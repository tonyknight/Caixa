---
id: 20261212-05-domain-chunkers-for-obsidian-vaults-photos-and
title: "Domain chunkers for Obsidian vaults, Photos, and Videos"
type: feature
priority: high
status: todo
created: 2026-12-12
updated: 2026-12-12
closed:
notes: "Execution gated until Obsidian, Photos, and Video collectors land on working; verify schemas first"
parent:
depends_on:
- 20261212-02-derived-index-sqlite-schema-watermarks-and-read
- 20261212-04-domain-chunkers-for-pdf-messages-mail-and-social
subtasks: []
---

## Description

Extend `caixa/retrieval/chunkers.py` to index the three Phase 1.5+ domains once their collectors land on `working` (Requirement R4): Obsidian/Markdown vaults (heading-aware sections + `[[wikilinks]]`), Photos (EXIF/GPS/place/album/caption/OCR cards), and Videos (timed Whisper `start_ms..end_ms` segments).

**Pre-condition at execution time:** Verify exact table and column names against the landed Obsidian, Photos, and Video schemas before writing code (stop and update Requirements if any collector deviates from the Phase 1.5+ readiness contract).

## Acceptance criteria

- [ ] Obsidian/Markdown chunker splits on `#` headings preserving hierarchy breadcrumbs (`heading_path` / slug / `^block-id`), frontmatter dates & tags, and populates bidirectional/directed `item_links` from `[[wikilinks]]` and identity links.
- [ ] Photo chunker generates searchable text cards from EXIF timestamps, GPS `(latitude, longitude)`, reverse-geocoded place text, album/title, captions, OCR text, and `depicted` people (leaving `visual` space slots ready per D4).
- [ ] Video chunker splits Whisper transcript segments into overlapping time windows preserving exact `(start_ms, end_ms)` locators alongside capture time, place/GPS, and people metadata.

## Context

- Requirements: R4, D4, *Risks and assumptions (Phase 1.5+ schema variance)*.
- Files: `caixa/retrieval/chunkers.py`, `tests/test_perf_retrieval_chunkers_media.py`.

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
