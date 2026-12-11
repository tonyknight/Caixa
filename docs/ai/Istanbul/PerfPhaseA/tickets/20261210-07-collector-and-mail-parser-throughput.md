---
id: 20261210-07-collector-and-mail-parser-throughput
title: "Collector and mail parser throughput"
type: feature
priority: medium
status: todo
created: 2026-12-10
updated: 2026-12-10
closed:
notes: ""
parent:
depends_on: []
subtasks: []
---

## Description

Fix parser and mail verification throughput bottlenecks (Requirement R7): bulk iMessage attachment loading and cached handle/group formatting, directory-listing cache in Google Voice and Voicemail parsers, single-pass offset-based `MboxParser`, and contiguous range verification in `caixa/mail/write.py`.

## Acceptance criteria

- [ ] `imessage_database_parser.py` loads attachments in bulk (1 connection, not per message) and caches `_enhance_contact_name` and `_generate_chat_name` per handle/chat.
- [ ] `google_voice_parser.py` and `voicemail_parser.py` cache directory contents once instead of calling `.glob()` per attachment.
- [ ] `mbox_parser.py` reads the `From ` envelope from raw bytes without calling `box.get_message(key)`, avoids reading/pickling full raw bytes into worker IPC, and decodes/hashes inline attachments once (not twice across `_content_ids` + `_attachments`).
- [ ] `caixa/mail/write.py` verifies written `.part` files using contiguous chunk ranges (not strided `[i::count]` slicing) and filters `wanted` positions in SQL.

## Context

- Requirements: R7.
- Files: `tools/chattr/src/chattr/parsers/{imessage_database_parser,google_voice_parser,voicemail_parser,mbox_parser}.py`, `caixa/mail/write.py`.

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
