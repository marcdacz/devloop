# Local agent routing template

Append this block to `~/.config/opencode/AGENTS.md` outside the managed
`devloop:workflow` block. Replace the placeholders with your local provider/model
IDs and private paths. Keep credentials and machine-specific bindings out of this
repo and out of shared instructions.

```markdown
<!-- local:agent-routing begin -->
## Routing

- `<worker-provider>/<worker-model>` is an optional cost-saving implementer for
  bounded work where delegation saves tokens or time.
  `<coordinator-provider>/<coordinator-model>` coordinates, prepares preflights,
  reviews diffs and runs final validation; it may directly apply predecided
  mechanical edits (exact renames, literal replacements, path moves, comment
  removals). Do not run worker sessions in parallel; one writer per file. If the
  worker is unavailable, stalled or fails twice, stop and ask the owner before
  implementing directly.

## Slice contract

- One file or tightly coupled pair; one behavior cluster and 1-3 tests (max 5
  medium); exact APIs, signatures, constants, helper names and expected
  assertions copied from known-good code; focused command per test; explicit
  stop conditions.
- Avoid open-ended discovery unless the slice is a design task. Keep essential
  constraints first and repeat stop/budget rules at the end.
- Do not put production changes or testability refactors in a coverage/test-only
  slice; record a found defect and propose a separate task.
- Bulk mechanical changes: coordinator supplies exact old-to-new mapping; the
  worker applies it with a terse report (files, count, `git diff --stat`) and no
  mapping tables, explanations or tests. Keep one file per slice; these count as
  small slices (15-minute cap). Coordinator reviews the diff and runs focused
  checks before committing each batch, then the full gate; verify all worker
  claims.
- Do not embed private ticket, acceptance-criterion or decision IDs in code
  comments; describe behavior directly.

## Execution budget

- Hard cap 30 minutes wall time per worker slice (15 minutes small). Record
  dispatch time and check observable progress at ~10 and ~20 minutes. At 30
  minutes interrupt and review unless clearly seconds from green; never leave a
  worker running 1h+ unattended. Session liveness is not progress.
- If a focused check is red with no progress for 3-5 minutes, or the worker fails
  twice without new evidence, interrupt, inspect the partial diff, record the
  cause, and split or narrow the slice. Never resend the same prompt unchanged.
- Worker time is dominated by reasoning and output; keep prompts and reports
  terse. Check tool availability before dispatch; missing tools are the
  coordinator's check to run, not the worker's. Do not accumulate unvalidated
  commits.
- Run the cheapest focused check after each substantive edit and each added
  test, before adding more; stop on the first red check and report full error
  output. Run only the coordinator's full gates/formatting/scripts.

## Evidence and handoff

- Record each slice's start/end, duration, tests, focused result, coverage delta
  and blockers in local notes. Prefer a fresh worker for new work; same session
  only for tiny bounded follow-ups.
- Never edit worker-owned files while a worker is live; wait until idle, inspect
  the partial diff, then rerun focused checks and full gates before accepting.
  For multi-slice work, use a fresh read-only review against the bounded diff
  before push.
- Verification commands given to the user must be self-contained blocks or
  checked-in scripts: set paths up front, use `set -euo pipefail` where
  applicable, use unique nonexistent logs, and print final paths.
<!-- local:agent-routing end -->
```
