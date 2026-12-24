# Delegated implementation slices

Use this procedure when a coordinating session delegates implementation to worker
sessions. The guidance is model- and harness-agnostic: model selection, parallel
limits, expected wall-time budgets and monitoring mechanisms belong to local
harness or project configuration, not shared skills.

## Roles and responsibility

- The coordinator owns scope, preflight, dependency and capability checks,
  acceptance decisions, formatting, full validation gates, evidence, review and
  handoff. The coordinator remains responsible for the final result.
- A worker implements only the approved slice and reports evidence. Workers do
  not silently expand scope, redesign contracts, weaken tests or edit unrelated
  files.
- Keep one writer per file at a time. The coordinator may prepare non-overlapping
  docs or probes while a worker edits source, but must not touch worker-owned
  files or run conflicting builds against the same target directory.

## Slice sizing

- Default to one file or a tightly coupled pair (for example implementation plus
  its direct types or an existing module and its tests).
- Keep one clear deliverable and one focused verification command per slice.
  Split by cohesive behavior or entry point, not arbitrary line counts.
- Split early when a slice would introduce multiple new modules, cross-file
  contracts, generated assets or long-running model/build experiments. Run
  risky dependency, capability or toolchain probes in the coordinating session
  before dispatching implementation.
- Right-size test slices: add focused tests in the implementation slice when
  small; otherwise batch closely related tests for the same module into one
  bounded test slice instead of creating a session per test theme.

## Preflight handoff

Before dispatch, give the worker:

- repository or worktree path and base revision;
- allowed files and an explicit list of files not to touch;
- existing public/internal signatures, field names, error types and patterns
  taken from the current source — never guessed;
- required behavior, edge cases and deterministic tie-breakers;
- focused test and lint command(s), expected duration and stop conditions;
- report shape: changed files, commands run, results, uncertainties/risks.

Inspect current code before writing the prompt when anything may have changed.
State assumptions explicitly and give the worker permission to report a mismatch
instead of inventing an API.

## Monitoring and stop conditions

- Use a configurable wall-time or progress budget appropriate to the slice and
  local harness. Record expected duration before dispatch; small slices should
  normally finish well within it, while large spikes/slices should be split or
  given an explicit larger budget.
- Observe progress through the harness's available lifecycle or session tools.
  If a worker appears stalled, makes no useful progress, or exceeds its budget,
  interrupt it, inspect partial changes and logs, record the cause, and split or
  narrow the slice. Never resend the same prompt unchanged.
- Stop after two failed attempts on the same error without new evidence. Report
  the blocker, exact failing output and next diagnostic instead of looping.
- Prefer a bounded follow-up in the same worker conversation for targeted fixes
  or one-test additions; this preserves slice context. Start a fresh worker when
  the task changes materially or the existing conversation is polluted by a
  failed approach.
- Keep worker validation focused: targeted tests and lint for the slice. Run the
  complete project gate, coverage, benchmarks, model downloads, packaging and
  visual capture in the coordinating session unless explicitly part of the
  slice.

## Review, follow-up and integration

- After each slice, review the actual diff, run formatting and focused checks,
  and confirm only allowed files changed. Reject scope drift or unexplained
  edits; never accept based on a process exit code alone.
- For corrections, send a bounded delta prompt with exact failing cases and
  expected behavior. Re-run the focused guard after fixes; add regression tests
  when the bug was not previously covered.
- Before committing or pushing a multi-slice feature, run a fresh read-only
  review against the bounded combined diff, approved decisions, acceptance
  criteria and evidence. Resolve findings with focused follow-ups and review the
  changed hunks/evidence again.
- Commit at coherent, reviewable checkpoints once approved; commit, push, merge
  and publication remain separate actions requiring their own authorization.

## Worktree and tree hygiene

- When local policy requires worktrees, create or reuse a dedicated task
  worktree from the recorded base revision before the first edit, and keep the
  primary checkout untouched. Do not stack multiple uncommitted tasks in one
  worktree.
- Preserve unrelated changes. Do not run whole-repository formatting over a
  worker's slice until reviewing its diff; formatting fixes belong to the
  coordinator or a bounded follow-up.
