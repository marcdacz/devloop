---
name: devloop-plan
description: Plan approved work at the appropriate depth, from a bounded preflight to a full backend or frontend spike.
---

# Plan before implementation

Read the request, project rules, existing behavior, decisions and project-owned plans before asking for missing information. Use their vocabulary and preserve private plans. No new skill creation. Choose the least extensive level that covers the actual change and its approval requirements:

1. **Lightweight preflight** for small fixes, tests, documentation or configuration within existing scope: identify the baseline, permitted paths, focused check and stop condition.
2. **Implementation plan** for work within an approved architecture: identify observable slices, dependencies, acceptance checks and the approved revision; make the next authorized slice concrete.
3. **Full spike** for new architecture, API/IPC or schema contracts, or material UI design: bound the question, inspect current behavior, separate measurements from proposals and provide deliverables, numbered acceptance criteria and a planning document. Keep experiments private and production unchanged.

Change size does not waive a contract or design gate: even a tiny new IPC command requires its own approval. Follow project approval rules at every level. Stop planning once the next approved slice is clear; when approval is missing, prepare the concrete proposal and stop the affected work.

## Backend and frontend
For a full backend spike, read [references/backend-spike.md]. Specify schema, API/command request, success and error, worked current-vs-proposed examples, validation, decisions, risks and tasks. Mark unaffected sections not applicable; never invent HTTP endpoints for IPC-only apps.

For a full frontend spike, read [references/frontend-spike.md]. Deliver runnable Storybook from reusable components plus planning document; keep the design system. Verify production states separately; a preview does not prove production.

Storybook worktrees: create/resume before source; keep reviewable source outside ignored paths with ordinary `git diff` (`git add -N`), generated output out, planning/evidence private ([references/frontend-spike.md](references/frontend-spike.md)). Worktrees grant no commit/publication permission. Prototype checkpoints need explicit owner request on a dedicated local branch; merge/push/integration stay separate. Design approval never clears a backend prerequisite or contract. Keep review builds open; open and assert exact stable links.

## Tasks, approvals, contracts
When project scope requires feature tasks, read [references/feature-tasks.md](references/feature-tasks.md). Produce linked tasks with stable IDs, acceptance criteria, dependencies, validation and demo scenarios; keep a separate Mermaid breakdown per mini feature, never one roadmap diagram. Reconcile merged code with prerequisite records; merge consent proves neither native verification nor completion. Record removed dependencies; pin the baseline without marking upstream done; preserve historical references and update ID, criteria, links, table and diagram together when splitting/renaming unstarted tasks.

Start only after required spike/design approval. Record owner and approved revision; scope/contract changes need renewed approval. Investigation is not approval. With a proposed source spike, report the unmet prerequisite and do the unblocking spike; never invent schema, identity rules or a contract. If plan text differs from approval, record approval against the revision read, list behavioural deltas, and mark the edited hash working, never approved.

An approved plan never pre-approves unseen interfaces. Any new/changed API/IPC command, payload field, error shape, table, column, index or migration is its own gate: explain user-visible effect, show request, success and representative error with one named worked scenario (expected rows/counters), list provisional decisions and await explicit approval. Mid-implementation shapes stay provisional behind the private harness. Use [templates/contract-proposal.md](templates/contract-proposal.md).

Settle capability promises with one bounded real-runtime probe on synthetic inputs; record limits, keep probe code out of production, replace hedges with measurements. See [references/capability-probes.md](references/capability-probes.md).

When a change introduces third-party code, model weights, runtime binaries, datasets or bundled assets, apply [references/asset-intake.md](references/asset-intake.md) before committing to redistribution, runtime/network behavior, footprint or packaging claims.

## Handoffs and routing
Open with outcome, scope and decision. Recommend fix now, defer to named task, or accept with stated limitation. Separate owner-verifiable checks from automated/independent evidence. Record demo disposition without assuming consent. Handoffs carry canonical links, approved revision, branch/worktree, project routing, evidence and remaining criteria. Follow approved project routing; this skill specifies no model or harness. Owner-controlled escalation needs explicit approval; never silently upgrade, fallback or spawn a supervisor.
