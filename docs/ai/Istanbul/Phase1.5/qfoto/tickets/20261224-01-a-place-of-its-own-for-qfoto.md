---
id: 20261224-01-a-place-of-its-own-for-qfoto
title: "A place of its own for qfoto"
type: chore
priority: high
status: todo
created: 2026-12-24
updated: 2026-12-24
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---
## Description

`tools/qfoto/` as a package of its own, with the qfoto repository's first commit joined to Caixa's
history, its tests and type checks running, and nothing in it yet but the `qfoto` command's version
and help.

## Acceptance criteria

- [ ] `git subtree add` brought in the qfoto repository's commit (README and MIT licence), unchanged, from a clone with its whole history.
- [ ] `tools/mirror/mirror-chattr.sh --prefix tools/qfoto --dry-run` against the qfoto repository reports a fast-forward; nothing is pushed.
- [ ] `pip install -e tools/qfoto` works in an environment without Caixa and Chattr, and `qfoto --version` and `qfoto --help` answer.
- [ ] Its tests run on their own and in Caixa's suite (`testpaths`); mypy is strict and clean.
- [ ] `NOTICE` names qfoto, its licence and what it installs.

## Context

D1, D4, R1; `tools/mirror/`, `NOTICE`, `pyproject.toml`.

## Subtasks

Written with the implementation plan, when the ticket is reached.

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
