---
id: 20261130-13-group-texts-and-mail-sections
title: Group Texts and Mail sections
type: feature
priority: medium
status: in-progress
created: 2026-11-30
updated: 2026-11-30
closed:
notes: ''
parent:
depends_on:
- 20261130-08-chattr-in-a-box-lists-and-entries-as-data
- 20261130-09-the-base-page-and-the-sidebar
subtasks: []
plan_status: in-progress
current_task: T02
---
## Description

Group Texts and Mail as sections: groups as tiles; one page per mail account in `Mail/`, with its
labels as filters and its conversations in a virtual list.

## Acceptance criteria

- [ ] `Groups/Group Texts.html` shows the groups.
- [ ] `Mail/<account>/<account>.html` lists the account's conversations, newest first, filtered by label.
- [ ] `index.html` holds no mail list.

## Context

Requirements: R7, D10. `caixa/shell/`; Chattr's lists as data (ticket 8).

## Subtasks

See the implementation plan.

## Implementation plan

Status: in-progress
Current task: T02

**Design:**

- **`caixa/shell/chattr_lists.py` (new):** where Chattr's lists live in a box
  (`.caixa/work/chattr/lists.json`, written by Chattr's data mode, ticket 8; turned on in ticket 19),
  and `load(box)`, which gives `{}` when there are none.
- **A section can draw several pages, and keep data beside each:**
  - `draw` may return `{path: (heading, content)}` as well as one page's content;
  - a data key may name its folder (`Mail/<account>/conversations`), its pieces then sit in that
    folder's `.data/`, linked from a page there.
- **Group Texts** (`Groups/Group Texts.html`): one tile per group (name, items, years), linking
  to its page, `Groups/<Name>/<Name>.html` (drawn by Caixa in ticket 15). Groups are few, so the
  tiles are in the page.
- **Mail:**
  - `Mail/Mail.html` lists the accounts, each with its conversations;
  - each account has `Mail/<account>/<account>.html` (D10), with its conversations as data
    (`Mail/<account>/.data/conversations-<n>.js`), newest first: date, subject, person, mails,
    labels, and the conversation page's link (Chattr's, unchanged);
  - its labels are filter buttons (Inbox and Sent first, then by name).
- **`shell.js` (`Caixa.mail`):** the account's conversations in a `Caixa.list`, narrowed by a
  label (All, or one), newest first.
- `index.html` already holds no mail list (ticket 10).

### T01: The Group Texts and Mail pages

- Files: new `caixa/shell/chattr_lists.py` and `caixa/shell/collections.py`;
  `caixa/shell/draw.py`, `caixa/shell/builtin.py`; new `tests/test_shell_collections.py`.
- RED: neither page is drawn.
- GREEN, from a lists file stood in:
  - Group Texts shows each group with its link;
  - Mail lists both accounts;
  - each account's page exists, with its conversations' data in its `.data/` (newest first, the
    links reaching Chattr's conversation pages) and its labels;
  - with no lists file, both pages say there is nothing yet;
  - `index.html` holds no conversation.
- Verify: `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_collections.py tests/test_shell_draw.py
  tests/test_shell_data.py`, then `python -m mypy --python-version 3.12 caixa`.
- [x] done
### T02: The account's conversations, by label

- Files: `caixa/shell/templates/shell.js`; `web/tests/shell-script.test.ts`.
- RED: there is no `Caixa.mail`.
- GREEN: 2,000 conversations show newest first, at most 500 rows in the page, and the Sent label
  keeps only Sent's.
- Verify: `pnpm --dir web exec vitest run shell-script`, then `PYTHONUNBUFFERED=1 python -m pytest
  -q tests/test_web_server.py`.

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
