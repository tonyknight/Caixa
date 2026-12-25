---
name: bora-tdd
description: Use when implementing a feature, bugfix, or plan task in a bora project; before writing production code; or before marking a plan task or ticket done.
model_tier: premium
---

# bora-tdd

The `model_tier` field is an advisory hint for the host. Bora does not choose models.

No production code without a failing test first. Cycle: RED (write
test, confirm the failure is the right one) → GREEN (minimal code) →
load **`bora-verify`** (run the task's Verify command in this turn) →
next task.

Commit useful progress at any point, for this ticket only:
`bora dev commit <project_path> <ticket-id> --agent "<your name>" --partial "<summary>"`.
Leave the last task's changes for the ticket's finishing commit.

If you discover a bug this ticket did not cause, record it with
`bora dev bug add <project_path> "<title>" --ticket <ticket-id> --details "…"`
and ask the user whether to fix it here or leave it in the backlog. Keep
working meanwhile unless it blocks the ticket.

Do not invent `npm test` if the plan names `pytest` or `xcodebuild`.
Expected RED on a new test is **not** `bora-debug`. On unexpected
failure, load `bora-debug` before a second rewrite.

After the ticket is complete, return to `bora-execute` (do not ask what
next). Exceptions (ask the human): spike tickets, generated code,
pure config/docs.
