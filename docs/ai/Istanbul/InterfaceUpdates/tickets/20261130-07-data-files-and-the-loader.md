---
id: 20261130-07-data-files-and-the-loader
title: "Data files and the loader"
type: feature
priority: medium
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on:
- 20261130-06-the-section-contract-and-the-shell-s-drawing
subtasks: []
---

## Description

Data files and the loader: lists written as pieces of at most 2 MB in a hidden `.data/` folder
beside their page, loaded by script tag from disk and by fetch when served, and shown in a virtual
list.

## Acceptance criteria

- [ ] A list is written as pieces of at most 2 MB, each `Caixa.piece("<key>", <json>);`, in the section's `.data/` folder.
- [ ] From `file://` pieces load by script tag; through `caixa serve` by fetch, under the box's current policy.
- [ ] A missing or damaged piece is named in the page, and the rest of the page works.
- [ ] The virtual list keeps about 500 entries in the page at most.
- [ ] The window's file browser does not list `.data/` folders.

## Context

Requirements: R3, D6, D11. `caixa/shell/data.py`, `shell.js`; vitest for the loader and the list.

## Subtasks

See the implementation plan.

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
