---
name: devloop-ticket
description: Coordinate a ticket through readiness, execution, independent review and authorized handoff using local project policy.
---

# Work on a ticket

Read runtime-supplied project configuration and instructions first; clarify missing context before writes. Resolve the exact task ID from canonical frontmatter; the optional read-only `python scripts/ticket.py --config <local-project.toml> resolve <id>` never authorizes work. Evidence copies do not own status or approvals. See [references/project-config.md](references/project-config.md).

Read the task, plan, architecture, approvals and prerequisites; re-read sign-offs before declaring blocked. Record approval against the exact revision read, not an edited hash; carry later owner amendments literally. Distinguish design, contract and prerequisite approvals; identify missing gates and never treat merged code or investigation as sign-off. Owner-reported checks are not observed evidence. See [references/approvals.md](references/approvals.md).

Rehearsal or planning-only permits read/search and the configured delegation route, not implementation, status changes, builds, tests, fixtures, demo preparation or capture. Report readiness, routing, decisions and remaining gates.

For authorized execution, use the required dedicated session and isolated worktree; preserve unrelated work. Hand off canonical paths, approved scope/revision, amendments, criterion IDs, dependencies, boundaries, routing and evidence. Do not parallelize dependent stages or spawn workers merely for context. Follow project-owned routes; no model or harness is prescribed. Never silently substitute, fall back or spawn a supervisor; escalation requires explicit owner approval. See [references/worktrees.md](references/worktrees.md).

Treat worker summaries as claims: inspect commands and evidence, run missing required gates on the same candidate and spot-check behavior. A slice gate covers its focused checks; task completion requires the full project gate and all task criteria, not just passing slice checks. Map every criterion to current-revision evidence; reuse only while relevant inputs remain unchanged. Guard tests must fail when their protection is removed. Stop after two unsuccessful fixes without new evidence. See [references/handoffs.md](references/handoffs.md).

Use a fresh independent read-only reviewer, not the implementer or coordinator, with approved routing, actual diff, amendments and evidence. No edits, launches, capture or publication; never weaken permissions. Report route blockers. Fix findings, rerun invalidated gates and obtain focused review; close findings only on reviewer withdrawal or written owner acceptance. See [../devloop-review/references/independent-review.md](../devloop-review/references/independent-review.md).

Resolve recording disposition before preparation or capture: required, explicitly waived with task-specific owner evidence and agreed alternative verification, or deferred and incomplete. Required video needs safe synthetic fixtures, real behavior and inspected playback; a render alone proves nothing. Follow [../devloop-demo/SKILL.md](../devloop-demo/SKILL.md).

Completion requires all criteria, validation, review and recording disposition at the current revision. Update task, table and diagram consistently; report scope, revision, checks and remaining gates. Commit, push, merge and publication require separate authorization; keep private plans and future scope out of public handoffs. See [references/publishing.md](references/publishing.md).
