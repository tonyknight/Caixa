---
id: 20261229-19-the-command-and-the-questions
title: The command and the questions
type: feature
priority: high
status: done
created: 2026-12-29
updated: 2026-12-29
closed: 2026-12-29
notes: ''
parent:
depends_on: []
subtasks: []
plan_status: done
---
## Description

`qvideo` alone asks step by step; and what another program will use.

## Acceptance criteria

- [x] `import`, `scan`, `rebuild`, `lookup`, `tags` and `serve` each say in plain words what they did.
- [x] `qvideo` without a command asks one question after another.
- [x] Everything can be called from Python, with progress, cancelling and a result.
- [x] A vault can be copied or moved whole.

## Context

Requirements: D31; R15.

## Subtasks

See the implementation plan.

## Implementation plan

Status: done
Current task: 

What qaudio has for this is taken over where it fits (whole.py, remove.py, commands.py, interview.py). The list of artists that are probably one (D18, Rules section 8) has no place yet: `lookup --check` asks about them first, before it asks who is meant.

### T01: A whole vault, copied, moved or taken away

Files: src/qvideo/whole.py, remove.py, alike.py, cli.py; tests/test_whole.py, test_remove.py, test_alike.py

Copy or move a vault with everything in it, each file checked and none read again; delete one that a program brought in, but nothing that a person put there; list artists that are probably one, and ask about them.

Verify: python -m pytest -q tests/test_whole.py tests/test_remove.py tests/test_alike.py tests/test_cli.py

- [x] done

### T02: What another program calls

Files: src/qvideo/commands.py; docs/Using qvideo from another program.md; tests/test_commands.py, tests/browser/elsewhere.test.mjs

Everything the command does, the tags and their answers, the people file, what is in a vault, undoing; with progress, cancelling and a result. Each promise is written down and tried the way another program would.

Verify: python -m pytest -q tests/test_commands.py; node --test tests/browser/elsewhere.test.mjs

- [x] done

### T03: The questions

Files: src/qvideo/interview.py, cli.py; tests/test_interview.py

`qvideo` alone: import, open the player, bring up to date, who and what the tags are, with usual answers and a last look before anything is done.

Verify: python -m pytest -q tests/test_interview.py tests/test_cli.py

- [x] done

## Completion report

- **Outcome:** qvideo without a command asks one question after another: bring videos in (copy, move, or use them where they are), open the page, bring a vault up to date, or say who is who; after an import of home videos it asks at once who and what the tags are. Its commands are import, scan, rebuild, lookup, tags and serve. lookup --check also goes through artists that are perhaps one. scan takes a folder with several vaults. Everything can be called from Python (qvideo.commands), with progress, cancelling and a result, and a vault can be copied, moved or removed whole. What another program may rely on is written in Using qvideo from another program.
- **Files:** src/qvideo/{commands,interview,whole,remove,alike,cli}.py; docs/Using qvideo from another program.md; Rules, sections 8 and 12; tests/test_{commands,interview,whole,remove,alike,cli}.py; tests/browser/elsewhere.test.mjs
- **Errors:** Found by the tests and corrected: what lies beside a video at the top of a folder that is used where it lies, such as subtitles, was not copied with the vault; a tag answered from Python in small letters was shown so.
- **Verify:** pytest test_cli, test_lookup, test_alike: 22 passed; test_commands, test_interview, test_whole, test_remove, test_documents: 50 passed; elsewhere.test.mjs: 3 passed; mypy: no issues in 72 files; black: clean.

## Review

Every call and every field of a result is named in the document, which a test checks, and the example in it is run. One difference to qaudio: take_in has no usual purpose, as music videos taken for home videos would ask about artists as if they were people.

## Notes

Append-only running log. Each entry dated.
