# Implementation evidence and test sensitivity

## Focused checks and validation gate
Run focused tests during edits and the complete required validation gate before handoff. Save full logs locally and return concise outcomes. Build and verify at the identified commit in an isolated worktree or clean checkout, so a dirty primary tree cannot silently change what the evidence describes. Use one worktree per task from the recorded base revision: when an earlier task's uncommitted delivery still sits in a worktree awaiting commit approval, start the next task in a fresh one rather than stacking two diffs that later review and the handoff hash can no longer separate. Reuse evidence only when relevant source, configuration, dependencies and environment are unchanged; identify invalidated evidence explicitly. Run appropriate tests and validation for the actual change. Map every acceptance criterion to observed evidence at the current commit or diff revision.

## Test naming and isolation

Follow the project's test naming conventions; if it has none, use unit
`[MethodName]_[Scenario]_[ExpectedResult]`, integration
`[Command]_[Scenario]_[ExpectedOutcome]`, E2E `[Action]_[Target]_[Outcome]`,
and performance `[TestType]_[ServiceOrJourney]_[TrafficShape]`. Use PascalCase
segments in test titles and snake_case for Rust identifiers. Keep tests in the
project's standard layout (unit beside source or in the agreed test tree,
integration in the platform's integration suite, E2E in dedicated spec folders).
Do not encode private ticket IDs, acceptance-criterion numbers or planning
decision IDs in code comments, test names, fixtures or committed docs; describe
the behavior directly. Planning references belong in the project task store.

## Tests must fail without their guard
Every test that asserts a guard must fail when the guard is removed: valid prerequisites, so a foreign-key violation cannot stand in for the rule under test; one isolated constraint per case, so a second unique key is not what rejects the row; and failure injected through the real entry point, so the production transaction boundary is what rolls back. A suite that passes with its protection deleted is worse than none, because it buys confidence. Backend changes require the same criterion-by-criterion verification as frontend changes.

## Stateful changes: verify repeat runs

Changes to indexing, deduplication, caches, anchors/grouping, derived metadata or incremental state must be verified across repeated identical runs, not only a single fresh run. Include a regression test that executes the same input twice and asserts the second run is stable: no unexpected writes/copies, same counters/outputs, unchanged destination media and coherent database state. When feasible, also provide a reproducible two-run smoke/UAT script that a reviewer or owner can run against a representative fixture or isolated copy; record its output. Fix any mutation/invalidation path that makes reruns diverge.

## Visual evidence

When UI text, layout, completion output or sample generators change, update the render/sample generator and the PTY/visual smoke assertions in the same change; old assertions or samples are stale evidence. Capture actual scrollback/output for final states when possible, crop screenshots to clean bounds, verify dimensions, and inspect the final artifact before citing it. Documentation claims about visual appearance must name the artifact and revision they came from.

## Documentation and native-isolation claims
When the deliverable is documentation alone, label each claim with the evidence class it rests on — built and hash-verified, observed on the packaged artifact, or browser-only — and never merge them into one unqualified "verified". Documentation written before the native checks ran must be revised once they do; a reviewer reads the README against the evidence log and will fail claims the log does not carry.

Before running native launch, replacement or startup-failure checks that touch persistent paths, verify isolation using the same launch mechanism the check will exercise. Use a disposable OS account or an equivalent fail-closed sandbox; a shell-only `HOME` override does not establish isolation for launches mediated by the OS. If isolation cannot be established before launch, leave those checks pending rather than probing against real user data. Follow project rules for independent review and the Definition of Done.
