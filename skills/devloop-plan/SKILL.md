---
name: devloop-plan
description: Spike backend or frontend changes, record concrete contracts or Storybook designs, and derive implementation tasks with feature-scoped dependency diagrams.
---

# Spike before implementation

Read request, project rules, existing code and design system. Keep private plans out of public repositories, issues, PRs and artifacts. No new skill creation.

A spike is bounded: question, deliverables, numbered acceptance criteria, planning document. Inspect current behavior; separate measurements from proposals. Keep experiments and prototypes private; no production changes.

## Backend and frontend
Backend: read [references/backend-spike.md]. Specify schema, API/command request, success and error, worked current-vs-proposed examples, validation, decisions, risks and tasks. Mark unaffected sections not applicable; never invent HTTP endpoints for IPC-only apps.

Frontend: read [references/frontend-spike.md]. Deliver runnable Storybook from reusable components plus planning document; keep the design system. Verify production states separately; a preview does not prove production.

Storybook worktrees: create/resume before source; keep reviewable source outside ignored paths with ordinary `git diff` (`git add -N`), generated output out, planning/evidence private ([references/frontend-spike.md](references/frontend-spike.md)). Worktrees grant no commit/publication permission. Prototype checkpoints need explicit owner request on a dedicated local branch; merge/push/integration stay separate. Design approval never clears a backend prerequisite or contract. Keep review builds open; open and assert exact stable links.

## Tasks, approvals, contracts
Read [references/feature-tasks.md](references/feature-tasks.md). Produce linked tasks with stable IDs, acceptance criteria, dependencies, validation and demo scenarios; keep a separate Mermaid breakdown per mini feature, never one roadmap diagram. Reconcile merged code with prerequisite records; merge consent proves neither native verification nor completion. Record removed dependencies; pin the baseline without marking upstream done; preserve historical references and update ID, criteria, links, table and diagram together when splitting/renaming unstarted tasks.

Start only after required spike/design approval. Record owner and approved revision; scope/contract changes need renewed approval. Investigation is not approval. With a proposed source spike, report the unmet prerequisite and do the unblocking spike; never invent schema, identity rules or a contract. If plan text differs from approval, record approval against the revision read, list behavioural deltas, and mark the edited hash working, never approved.

An approved plan never pre-approves unseen interfaces. Any new/changed API/IPC command, payload field, error shape, table, column, index or migration is its own gate: explain user-visible effect, show request, success and representative error with one named worked scenario (expected rows/counters), list provisional decisions and await explicit approval. Mid-implementation shapes stay provisional behind the private harness. Use [templates/contract-proposal.md](templates/contract-proposal.md).

Settle capability promises with one bounded real-runtime probe on synthetic inputs; record limits, keep probe code out of production, replace hedges with measurements. See [references/capability-probes.md](references/capability-probes.md).

When a change introduces third-party code, model weights, runtime binaries, datasets or bundled assets, apply [references/asset-intake.md](references/asset-intake.md) before committing to redistribution, runtime/network behavior, footprint or packaging claims.

## Handoffs and routing
Open with outcome, scope and decision. Recommend fix now, defer to named task, or accept with stated limitation. Separate owner-verifiable checks from automated/independent evidence. Record demo disposition without assuming consent. Handoffs carry canonical links, approved revision, branch/worktree, project routing, evidence and remaining criteria. Follow approved project routing; this skill specifies no model or harness. Owner-controlled escalation needs explicit approval; never silently upgrade, fallback or spawn a supervisor.
