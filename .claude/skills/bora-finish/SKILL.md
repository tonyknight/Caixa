---
name: bora-finish
description: Use when a bora project has no remaining unblocked tickets (all done, or only blocked the human accepted as out of scope), verification of the project suite has passed, and the user needs to decide how to integrate. Use also when the user says the work is done, merge, or PR. Do not use after a single ticket if others remain.
model_tier: economy
---

# bora-finish

The `model_tier` field is an advisory hint for the host. Bora does not choose models.

1. Run **`bora-verify`** on the project suite. Failures: no menu.
2. Run `bora dev report build <project_path>`. Complete the generated
   testing-guide prose and any "(not recorded)" fields the ticket
   fragments left blank. Required before the menu below — not
   optional polish.
3. Run `bora dev bug list <project_path>` and show the user the release
   train's open bugs.
4. Read `origin_branch` and `feature_branch` from the briefing. Do not
   default to `main`. Ask if missing or ambiguous.

```
Board complete for <project_path>. What would you like to do?

1. Merge back to <origin_branch> locally
2. Push and create a Pull Request
3. Keep the branch as-is (I'll handle it later)
```

**Option 1:** checkout `<origin_branch>` and merge `<feature_branch>` into
it only. Never squash: ticket commits must survive. Run post-merge verify
if Requirements name one.

**Option 2:** recommend a merge commit or rebase merge on the PR, not a
squash merge, for the same reason.

**After option 1**, run `bora dev worktree clean <project_path>` from the
main checkout. Show the user what it would remove, and re-run with `--yes`
only if they agree. Never remove anything it keeps.

**When the release train itself ends**, ask which open bugs move on, then
run `bora dev bug carry <project_path> <next-train> <bug-id>…` for those.

Detached HEAD / external worktree: options 2 and 3 only.

Options 2–3: no auto-clean; offer cleanup only if the human asks.

Do not mark tickets `done` here. Note merge/PR URL on a ticket if useful.
Agent runs `git` / `gh` for the merge or PR — no `bora dev finish` command.
