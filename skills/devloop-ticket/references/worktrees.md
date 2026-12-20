# Worktree placement, movement and cleanup

## Placement and movement
Place worktrees under the project's configured worktree root, named `<repo>-<ticket>`, rather than beside the checkout: the checkout stays clean and may be shared with a dev session the owner is already running. When no root is configured, ask once and record it in the local project configuration.

Move a worktree with `git worktree move <old> <new>`, never a bare `mv` — the move rewrites the administrative links, while `mv` leaves an orphan whose `.git` still points at the old path. Moving one while a worker is mid-run invalidates the absolute paths it has already instructed itself to use and can invalidate build fingerprints under `target/`. Steer the worker with the new path immediately, tell it to retry an ENOENT command from the new root, and expect the first rebuild after a move to redo cached work.

## Inventory before handoff or cleanup
Before a fresh-session handoff or worktree cleanup, inventory `git worktree list --porcelain`, then run `git -C <worktree> status --short --branch` and `git -C <worktree> log --oneline <target>..HEAD` in each relevant worktree. Distinguish unmerged commits from unstaged, intent-to-add and untracked files; compare tracked paths with `git diff --name-status <target> -- <scope>` and check untracked paths separately against `git ls-tree`. A merged checkpoint does not include later local scripts or private review stories. Resume the existing dirty task worktree rather than creating a second implementation, and never delete or publish leftovers as part of session cleanup.
