---
id: 20261210-08-the-left-bar-s-social-section
title: "The left bar's Social section"
type: feature
priority: high
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: [20261210-06-the-facebook-and-instagram-importers]
subtasks: []
---

## Description

The left bar's Social section (R7, D11): Chattr's `links` slot accepts a tree, and Caixa gives it
each platform with its entries (Posts, Photos ▸ albums, Videos, Friends or Followers).

## Acceptance criteria

- [ ] A link in `links` may carry `links` beneath it, drawn with a fold as Mail's accounts and labels; today's flat groups draw exactly as before.
- [ ] After an import: Social ▸ Facebook ▸ Posts, Photos ▸ each album, Videos, Friends; Social ▸ Instagram ▸ Posts, Photos ▸ Posts, Stories, Archived, Profile pictures, Videos, Followers; entries with nothing in them are not drawn; counts on every entry.
- [ ] No Social section before any import; the same left bar on the index, the document pages and the Social pages; folds remembered.
- [ ] Chattr's tests and today's end-to-end tests of the index and document pages pass; screenshots looked at (R14).

## Context

R7, D11. `tools/chattr/src/chattr/templates/sidebar.html`, `sidebar.css`, `index.js` (folds), `caixa/documents/templates/document.js`, `caixa/documents/view.py` (`index_links`), `caixa/documents/sidebar.py`.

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
