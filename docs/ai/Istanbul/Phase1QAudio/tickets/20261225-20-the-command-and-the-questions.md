---
id: 20261225-20-the-command-and-the-questions
title: The command and the questions
type: feature
priority: medium
status: done
created: 2026-12-25
updated: 2026-12-25
closed: 2026-12-25
notes: ''
parent:
depends_on:
- 20261225-13-playlists
- 20261225-14-what-you-did-with-it
- 20261225-16-the-texts-templates-and-pictures
- 20261225-18-several-vaults-in-one-player
subtasks: []
---
## Description

`qaudio` alone asks step by step; the commands for those who know them; and what Caixa will use.

## Acceptance criteria

- [x] `qaudio` alone leads from nothing to a page that plays.
- [x] Every command of R18, with its progress and a plain summary.
- [x] Everything can be called from Python, with progress and cancelling, and is written down with a test for each promise.

## Context

Requirements: D34 to D36; R18.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task:

### T01: How far, how long, and all vaults at once
- Files: `src/qaudio/cli.py`, `src/qaudio/telling.py`; `tests/test_cli.py`.
- The line of progress says how long the rest takes, once that can be judged. `scan` and `lookup` of a folder with several vaults do each of them.
- Verify: `python -m pytest -q tests/test_cli.py`
- [x] done

### T02: The questions
- Files: `src/qaudio/interview.py` (new), `cli.py`, `telling.py`; `tests/test_interview.py` (new).
- `qaudio` alone: import (what for, from where, where to, copy, move or where it lies), open the player, bring a vault up to date, who is who, take over what Apple Music knows. It says what it will do, and how much there is, before it does it.
- Verify: `python -m pytest -q tests/test_interview.py tests/test_cli.py`
- [x] done

### T03: A page elsewhere, and the way back
- Files: `src/qaudio/answers.py`, `everyone.py`, `lookup/wanted.py`, `index.py`, `pages.py`, `serve.py`; `page/store.js`, `views.js`, `page.js`, `page.css`; `tests/test_answers.py`, `tests/test_index.py`, `tests/browser/elsewhere.test.mjs` (new); Rules section 6.
- `names.yaml` names one page or several about someone, shown where they are; and the way back, shown at the top. Only web addresses, and paths from the vault. The lasting links of D34 are tried from another page.
- Verify: `python -m pytest -q tests/test_answers.py tests/test_index.py tests/test_bring.py tests/test_lookup.py`; `node --test tests/browser/elsewhere.test.mjs`
- [x] done

### T04: The Python calls
- Files: `src/qaudio/commands.py` (new), `docs/Using qaudio from another program.md` (new); `tests/test_commands.py` (new).
- Everything the command does, with progress, cancelling and a result, and nothing printed; who is in a vault, and what they are on; an import taken back. Each promise of the document has its test.
- Verify: `python -m pytest -q tests/test_commands.py tests/test_documents.py`
- [x] done

## Completion report

- **Outcome:** `qaudio` alone asks what to do and leads from nothing to a page that plays. Every command says how far it is and how long it still takes, and takes a folder with several vaults. Names can have several pages elsewhere, and a vault a way back to what it is part of. Everything the command does can be called from Python, and an import can be taken back into a folder, with nothing deleted. What another program may rely on is written down.
- **Files:** `src/qaudio/interview.py`, `commands.py`, `undo.py`, `cli.py`, `telling.py`, `answers.py`, `arrivals.py`, `bring.py`, `index.py`, `scan.py`, `listening.py`; the page's `about.js`, `page.js`, `store.js`; `docs/Using qaudio from another program.md`, Rules sections 5 and 6, Schema; tests `test_cli.py`, `test_interview.py`, `test_commands.py`, `test_answers.py`, `test_rebuild.py`, `browser/elsewhere.test.mjs`.
- **Errors:** An episode's number that stood only in its first file name was lost at a rebuild since ticket 17; found by the whole suite, corrected, with a test of its own. No others open.
- **Verify:** Whole Python suite 595 passed; all page and browser tests passed (18 files, none failed); mypy clean (68 files).

## Review

2026-12-25. **Verdict: minors only.** Each promise of the document has a test that uses it as another program would, and the document's example is run. Minor: a file that is taken back and brought in again has the name it had in the vault, so a number that only its first name had is not known then. Minor: the failure from ticket 17 went unseen for three tickets, because only each ticket's own tests were run; the whole suite takes 50 seconds and is run at the end of each ticket from here on.

## Notes

Append-only running log. Each entry dated.

### 2026-12-25
The whole Python suite found one failure, there since ticket 17 T01: an episode's number that stood only in the name a file came with was lost when the file was read again or the database made again. It is now noted with the file's arrival (imports.jsonl) and kept.
