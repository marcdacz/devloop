---
name: devloop-implement
description: Implement approved tasks within scope, satisfy acceptance criteria with meaningful evidence, and maintain feature status for backend or frontend work.
---

# Implement an approved task

1. Read project rules, the approved revision and task, dependencies and decisions. Inspect the actual entry point and existing tests. Identify permitted paths, expected behavior, focused command and stop condition. For a bounded slice, use this preflight once.
2. Check approvals and scope first. Stop on a missing prerequisite, changed contract, design or scope. Preserve existing changes and tests. Record task status and evidence in the private project store when required.
3. Add one test per constraint through the real entry point. Verify that removing its guard fails the test. Make the smallest approved change. For coverage-only work, leave production files alone. Respect a launcher that owns execution. Name tests to project conventions; if none, use unit `[MethodName]_[Scenario]_[ExpectedResult]`, integration `[Command]_[Scenario]_[ExpectedOutcome]`, E2E `[Action]_[Target]_[Outcome]`, and performance `[TestType]_[ServiceOrJourney]_[TrafficShape]` (PascalCase title segments, snake_case Rust identifiers). Keep code comments free of private ticket IDs, acceptance-criterion numbers and decision IDs; describe behavior directly.
4. Run focused checks and the required gate. Report observed results, revision, evidence and gaps. Distinguish expected results from observed ones. Do not claim sensitivity without a failing control.
5. Require independent review and all applicable gates before completion. Follow project routing. No delegation, escalation, recording, publication, push, merge or commit without authorization. Stop after two failures without new evidence.

Read the [full workflow](references/full-workflow.md) for project records, approvals, delegated work, stateful and native checks, recording and handoff requirements. Use [evidence and tests](references/evidence-and-tests.md) for detailed checks.
