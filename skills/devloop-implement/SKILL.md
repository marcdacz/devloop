---
name: devloop-implement
description: Implement approved tasks within scope, satisfy acceptance criteria with meaningful evidence, and maintain feature status for backend or frontend work.
---

# Implement an approved task

Read project instructions, task, source spike, approved plan/design revision, dependencies and decisions from the private store; inspect existing changes and preserve unrelated work.

Start only when required spike/design approvals are recorded and dependencies satisfied. Implement only the approved outcome; reuse approved Storybook components and contracts. Never silently redesign, expand scope, change criteria or weaken tests; return discrepancies to the spike/owner. Later owner decisions win; if the handoff omitted one, name it and stop. See [references/scope-and-contracts.md](references/scope-and-contracts.md).

Uncovered interface/storage changes (command, event, payload field, error code, table, column, index or migration) need a provisional contract proposal behind the private harness until the owner answers; never invent or ship them.

Set the task in progress; update its mini-feature Mermaid diagram and task table with the note at meaningful checkpoints, never a project-wide roadmap diagram. Record blockers explicitly.

Use a fresh dedicated task session when local policy requires. Carry a compact handoff with approved scope/revision, canonical links, branch/worktree, project routing, evidence and remaining criteria; do not reload unrelated history. The implementer owns execution unless delegation is authorised. Follow approved routing and owner-controlled escalation; never silently switch models, fall back or spawn a supervisor. Obtain independent review from a fresh read-only reviewer per [../devloop-review/SKILL.md](../devloop-review/SKILL.md), with focused follow-up fixes. After two failed attempts without new evidence, report blocker and next diagnostic.

Run focused tests during edits and the complete required gate before handoff; save full logs. Build/verify the identified commit or exact reproducible diff/worktree fingerprint in an isolated worktree or clean checkout; one worktree per task from recorded base. Reuse evidence only while source, configuration, dependencies and environment are unchanged; label invalidated evidence. Map every criterion to current-revision evidence. Every guard test must fail when its protection is removed; test one isolated constraint per case through the real entry point. Backend and frontend get the same verification. Documentation claims name their evidence class and are revised after native checks. Prove native-check isolation through the launch mechanism; shell-only HOME is not OS isolation—leave checks pending otherwise. See [references/evidence-and-tests.md](references/evidence-and-tests.md).

Resolve recording disposition before demo preparation, configuration, permission request or capture: required, waived or deferred. Ask unless explicitly authorised. Waivers need explicit task-specific owner evidence and agreed alternative verification and waive no other criteria; deferred required recording remains incomplete. Owner-performed capture needs documented commands with hard cases and expected payloads; record owner-verified, never inspected video. Never claim video without footage. Required video shows real API/command/database behavior or frontend interactions; diffs or synthetic animation are insufficient. Use [../devloop-demo/SKILL.md](../devloop-demo/SKILL.md) or the project procedure; record path, scenarios, revision, validation and limitations privately. See [references/recording-disposition.md](references/recording-disposition.md).

Do not mark done or PR-ready until every criterion, applicable Definition of Done check and recording disposition is satisfied. Keep in-review/blocked when evidence, tools or approval are missing; update task, table and diagram together. Never commit, push, merge or publish without separate authorization; keep private plans and unimplemented scope out of public handoffs.
