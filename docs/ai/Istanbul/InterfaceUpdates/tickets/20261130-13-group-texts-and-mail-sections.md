---
id: 20261130-13-group-texts-and-mail-sections
title: Group Texts and Mail sections
type: feature
priority: medium
status: done
created: 2026-11-30
updated: 2026-11-30
closed: 2026-11-30
notes: Group Texts and Mail pages from Chattr's lists; Caixa.mail by label
parent:
depends_on:
- 20261130-08-chattr-in-a-box-lists-and-entries-as-data
- 20261130-09-the-base-page-and-the-sidebar
subtasks: []
plan_status: done
---
## Description

Group Texts and Mail as sections: groups as tiles; one page per mail account in `Mail/`, with its
labels as filters and its conversations in a virtual list.

## Acceptance criteria

- [x] `Groups/Group Texts.html` shows the groups.
- [x] `Mail/<account>/<account>.html` lists the account's conversations, newest first, filtered by label.
- [x] `index.html` holds no mail list.

## Context

Requirements: R7, D10. `caixa/shell/`; Chattr's lists as data (ticket 8).

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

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
- [x] done
## Completion report

- **Outcome:**
  - **`caixa/shell/chattr_lists.py`:** where Chattr's lists live in a box
    (`.caixa/work/chattr/lists.json`), `load`, and `data_option`, which ticket 19 gives Chattr.
  - **`caixa/shell/collections.py`:**
    - `Groups/Group Texts.html`: one tile per group, linking to `Groups/<Name>/<Name>.html`;
    - `Mail/Mail.html`: the accounts;
    - `Mail/<account>/<account>.html` per account: its conversations as data, newest first,
      linking to Chattr's conversation pages, and its labels (Inbox and Sent first);
    - with no lists, each says there is nothing yet.
  - **The drawing** now lets a section draw several pages (`{path: (heading, content)}`), and
    keep data in each page's folder (a key with a folder).
  - **`Caixa.mail`:** an account's conversations in a `Caixa.list`, by label.
  - The sidebar's account links use the same folder naming (`account_page`).
- **Files:** new `caixa/shell/chattr_lists.py`, `caixa/shell/collections.py`;
  `caixa/shell/draw.py`, `sections.py`, `builtin.py`, `templates/shell.js`, `shell-base.html`;
  new `tests/test_shell_collections.py` (4); `web/tests/shell-script.test.ts` (1 new).
- **Errors:** mypy flagged the drawing hook's type once it could return several pages; it is
  typed so.
- **Verify:** `PYTHONUNBUFFERED=1 python -m pytest -q tests/test_shell_collections.py
  tests/test_shell_draw.py tests/test_shell_data.py tests/test_shell_sidebar.py
  tests/test_shell_dashboard.py tests/test_shell_identities.py tests/test_web_server.py`: all
  passed. `pnpm --dir web exec vitest run shell-script`: 19 passed. mypy: 8 errors, the baseline.
- **Review:** clean. The group pages these tiles link to are drawn by Caixa in ticket 15, with
  the identity pages.

## Notes

Append-only running log. Each entry dated.
