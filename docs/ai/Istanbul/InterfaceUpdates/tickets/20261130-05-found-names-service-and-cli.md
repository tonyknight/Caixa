---
id: 20261130-05-found-names-service-and-cli
title: "Found names: service and CLI"
type: feature
priority: high
status: todo
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ""
parent:
depends_on:
- 20261130-03-authors-as-identities
- 20261130-04-tags-in-file-names-linked-to-identities
subtasks: []
---

## Description

The service methods and CLI for found names: list them with their best match and why; match,
make a new identity, keep as a tag, undo; and apply the decisions at the next import.

## Acceptance criteria

- [ ] `identities.names` lists pending found names by source, with item counts, the best match and its reason (same normalized name, an alias, a company suffix removed, names that occur together).
- [ ] `identities.match`, `identities.new` (with a kind), `identities.tag` and `identities.undo` work and link or unlink the items at once.
- [ ] `caixa identities names|match|new|tag` do the same from the command line.
- [ ] A decision is remembered: the next import applies it, and a name kept as a tag is not offered again.

## Context

Requirements: R10, D9. `caixa/service.py`, `caixa/cli.py`, new `caixa/identities/`.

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
