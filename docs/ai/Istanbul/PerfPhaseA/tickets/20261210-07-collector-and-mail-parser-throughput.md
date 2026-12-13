---
id: 20261210-07-collector-and-mail-parser-throughput
title: Collector and mail parser throughput
type: feature
priority: medium
status: done
created: 2026-12-10
updated: 2026-12-10
closed: 2026-12-10
notes: Collector and mail parser throughput work complete
parent:
depends_on: []
subtasks: []
plan_status: done
current_task:
---
## Description

Fix parser and mail verification throughput bottlenecks (Requirement R7): bulk iMessage attachment loading and cached handle/group formatting, directory-listing cache in Google Voice and Voicemail parsers, single-pass offset-based `MboxParser`, and contiguous range verification in `caixa/mail/write.py`.

## Acceptance criteria

- [x] `imessage_database_parser.py` loads attachments in bulk (1 connection, not per message) and caches `_enhance_contact_name` and `_generate_chat_name` per handle/chat.
- [x] `google_voice_parser.py` and `voicemail_parser.py` cache directory contents once instead of calling `.glob()` per attachment.
- [x] `mbox_parser.py` reads the `From ` envelope from raw bytes without calling `box.get_message(key)`, avoids reading/pickling full raw bytes into worker IPC, and decodes/hashes inline attachments once (not twice across `_content_ids` + `_attachments`).
- [x] `caixa/mail/write.py` verifies written `.part` files using contiguous chunk ranges (not strided `[i::count]` slicing) and filters `wanted` positions in SQL.

## Context

- Requirements: R7.
- Files: `tools/chattr/src/chattr/parsers/{imessage_database_parser,google_voice_parser,voicemail_parser,mbox_parser}.py`, `caixa/mail/write.py`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: done
Current task:

### T01: Bulk iMessage attachments, contact/chat caches, and GV/Voicemail directory caches
Files: `tools/chattr/src/chattr/parsers/imessage_database_parser.py`, `tools/chattr/src/chattr/parsers/google_voice_parser.py`, `tools/chattr/src/chattr/parsers/voicemail_parser.py`, `tools/chattr/tests/test_imessage_attachments.py`, `tools/chattr/tests/test_google_voice_parser.py`, `tools/chattr/tests/test_voicemail_parser.py`.
Notes: Replace per-message `ThreadPoolExecutor` + `connect_readonly` in `enrich_messages_with_attachments_parallel()` with single-connection bulk SQL loading on `self.conn`; cache `_enhance_contact_name()` and `_generate_chat_name()` on `iMessageDatabaseParser`. Replace per-attachment `.glob()` calls in `GoogleVoiceParser._beside()` and `VoicemailParser._database_entries()` with `os.scandir` directory caches.
Verify: `(cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_imessage_parser.py tests/test_imessage_attachments.py tests/test_imessage_commands.py tests/test_imessage_spam.py tests/test_google_voice_parser.py tests/test_voicemail_parser.py tests/test_voicemail_files.py)`
- [x] done

### T02: Single-pass offset MboxParser, single-pass attachments/CIDs, and contiguous mail/write.py checks
Files: `tools/chattr/src/chattr/parsers/mbox_parser.py`, `caixa/mail/write.py`, `tools/chattr/tests/test_mbox_accounts.py`, `tests/test_mail_write.py`.
Notes: Scan mbox offsets/lengths once without `mailbox.mbox.get_message()`, pass `(offset, length)` ranges to `_build_batch` (no raw bytes in worker IPC), and combine `_content_ids()` + `_attachments()` into one `_extract_attachments()` pass over MIME parts. In `caixa/mail/write.py`, filter wanted positions in SQL via `_selected_rows()`, replace strided `chunks` with contiguous slices in `_check()`, and avoid redundant seeks in `hash_ranges()`.
Verify: `PYTHONUNBUFFERED=1 .venv/bin/python -m pytest -q tests/test_mail_write.py tests/test_mail_scale.py && (cd tools/chattr && PYTHONUNBUFFERED=1 ../../.venv/bin/python -m pytest -q tests/test_mbox_threads.py tests/test_mbox_accounts.py tests/test_noisy_mbox.py) && .venv/bin/python -m mypy --python-version 3.12 tools/chattr/src/chattr/parsers/mbox_parser.py tools/chattr/src/chattr/parsers/google_voice_parser.py tools/chattr/src/chattr/parsers/voicemail_parser.py caixa/mail/write.py`
- [x] done

## Completion report

- **Outcome:** Eliminated per-message attachment DB connections and repeated contact/chat formatting in `iMessageDatabaseParser`, replaced `.glob()` calls in `GoogleVoiceParser` and `VoicemailParser` with `os.scandir`/`os.walk` directory caches, replaced `mailbox.mbox` full-message loading and raw IPC byte pickling in `MboxParser` with single-pass `_scan_mbox` offset ranges and single-pass `_extract_attachments()` decoding, and switched `caixa/mail/write.py` to chunked SQL position filtering and contiguous range verification.
- **Files:** `tools/chattr/src/chattr/parsers/{imessage_database_parser,google_voice_parser,voicemail_parser,mbox_parser}.py`, `caixa/mail/write.py`, `tools/chattr/tests/{test_imessage_attachments,test_google_voice_parser,test_voicemail_parser,test_mbox_accounts}.py`, `tests/test_mail_write.py`.
- **Errors:** Fixed reused `entries`/`matches` local variable names flagged by `mypy` in `voicemail_parser.py`; `mypy` reports `0` errors across all four modified Chattr parsers and `caixa/mail/write.py`, while `caixa` holds at `41 errors in 16 files`.
- **Verify:** T01 (`113 passed`, `0` mypy errors), T02 (`test_mail_write.py` + `test_mail_scale.py` -> `14 passed, 1 deselected`; Chattr `test_mbox_threads.py`, `test_mbox_accounts.py`, `test_noisy_mbox.py` -> `35 passed in 1.99s`; `0` new mypy errors).
- **Review:** Clean (zero `caixa` imports in `tools/chattr/src/chattr/parsers/`, diff scoped cleanly to R7).

## Notes

Append-only running log. Each entry dated.

### 2026-12-10
Completed T01: bulk iMessage attachments, contact/chat caches, and GV/Voicemail os.scandir caches (113 passed, 0 mypy errors).

### 2026-12-10
Completed T02 & review clean: offset-based MboxParser, single-pass attachments/CIDs, and contiguous mail/write.py checks (14 Caixa + 35 Chattr passed, 0 new mypy errors).
