---
name: bora-worktree
description: Use when starting or resuming bora-execute on a bora project; when the user asks for a branch or worktree; when a worktree or branch has a meaningless generated name; or when cleaning up finished worktrees.
model_tier: economy
---

# bora-worktree

The `model_tier` field is an advisory hint for the host. Bora does not choose models.

Names come from the release train and feature. Never invent a branch or
worktree name, and never accept one a tool generated.

## Start (default)

```
bora dev worktree create <project_path>
```

Do not ask first. It uses Orca when Orca manages the repo and plain git
otherwise, reuses an existing worktree on resume, and records
`origin_branch`, `feature_branch`, and `worktree` on the briefing. Work in
the folder it prints. Do not create worktrees any other way.

**The user names a branch and wants no worktree:**
`bora dev branch <project_path> --use <branch>`.

## Names

| | Branch | Folder |
| --- | --- | --- |
| Feature | `2026-Istanbul/Metadata` | `2026-Istanbul-Metadata` |
| Ticket, parallel work only | `2026-Istanbul/Metadata--20261221-03` | `2026-Istanbul-Metadata--20261221-03` |

Branches follow ReleaseTrain/Feature, with a year prefix if the repo's
latest branches for that train use one. If Bora reports a tie or a naming
conflict, ask the user; do not work around it.

A ticket worktree (`--ticket <id>`) starts from the feature branch, holds
only that ticket, and merges back into the feature branch.

## Already in a worktree with another name

Run `bora dev worktree adopt <project_path> --from <origin-branch>`, show
the user the new name, and re-run with `--yes` once they agree.

## Clean up

`bora dev worktree clean <project_path>` lists what is finished. Re-run
with `--yes` only after the user approves. It keeps anything unmerged,
uncommitted, locked, or not created by Bora. Never use `--force`, and never
delete worktrees or branches yourself.
