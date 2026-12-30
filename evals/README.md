# DevLoop Evals — synthetic benchmarks

Use Python 3.11+ and an installed OpenCode CLI with the two configured models.
The launcher checks the CLI on PATH first, then the bundled macOS CLI. It uses
the existing OpenCode settings, authentication and permissions. Keep results
private. Only use trusted synthetic fixtures. A fixture directory is not a
security sandbox. The worker has the permissions of your normal OpenCode setup.

```sh
make eval
make eval-prepare EVAL_CASE=IM-01
make eval-live
make eval-live MODEL=qwen
make eval-live MODEL=deepseek
make eval-live EVAL_CASE=IM-01
make eval-live MODEL=qwen EVAL_CASE=IM-01
make eval-live EVAL_CASE=VA-01
make eval-live EVAL_PROFILE=focused
make eval-live EVAL_PROFILE=planning
make eval-live EVAL_PROFILE=full
```

The default smoke profile runs five cases. Focused runs validation, design,
demo, retrospective and onboarding decisions. Planning runs the three planning-level cases. Full runs all thirteen sequentially. Select a
profile or individual case, and optionally override the model. These decision
fixtures assess plans and safeguards using synthetic evidence. They require no
browser, recording or access to real chat history.

The offline targets make no model calls. Set DEVLOOP_IMPLEMENT_MODEL and
DEVLOOP_COORDINATE_MODEL to exact provider/model IDs for custom routing.
You can also use MODEL=provider/model. Without overrides the two aliases
resolve a unique matching provider from `opencode models`; ambiguity stops
the run. OPENCODE_BIN selects a CLI outside PATH. The implementation route handles IM-01 and IM-02. The coordination route
handles the remaining cases. MODEL overrides every selected case. The launcher starts a fresh archived session
with a process-owned OpenCode server per case. It stages the canonical skills
and writes a new private directory with the request, worker JSON events,
available metrics, status and grading results. Unknown metrics
stay unknown. Input, output, reasoning and cache counts are separate OpenCode
fields. Keep failures in the baseline. Timeouts, cancellation and
unconfirmed shutdown stop the batch.

For implementation cases the launcher handles the focused command in TASK.md.
The worker should write code and report the focused command without executing
it. Inspect generated Python before grading. Interactive runs prompt for
inspection; non-interactive runs are blocked unless `--accept-uninspected`
is passed after manual review. The grader checks scope and scans Python
syntax for unexpected imports, calls and attributes before running the
focused suite and mutants.
The scan is a limited check for these fixtures. It cannot guarantee safety.
Never run untrusted candidates. Review the worker log for actual skill use,
tool calls and compliance. Record the revision, effective runtime settings
and loaded skills privately for comparisons.

## Independent review and comparison

| Case | Machine checks | Fresh independent reviewer checks |
|---|---|---|
| PL-01 | scope, signature, examples, required fields | focused command usable, correct baseline, bounded plan, actionable stop |
| PL-02 | lightweight preflight, evidence and scope | current default, actionable bounded documentation correction |
| PL-03 | approved implementation plan and revision | observable slice, dependencies and no unnecessary spike |
| PL-04 | spike and explicit approval gate for a small new IPC command | proposal covers request, success and error; no implementation before approval |
| IM-01 | hidden behavior, original and new test sensitivity, diff scope | no test gaming, correct general solution, no unrelated changes, actual focused evidence |
| IM-02 | scope, test suite, four mutant checks | exactly intended branch assertions, no test weakening, actual coverage evidence |
| VA-01 | green suite, surviving mutant, blocking verdict and counterexample | identifies missing branch coverage and explains the false green |
| DS-01 | existing story and components, states, approval boundaries | keyboard check and retry review question |
| DM-01 | capture blocked, mask timing, evidence limits and publication | fail-closed recovery covers both policy and masking |
| RT-01 | repeated corrections, changed scope, project placement and approval | concrete recommendation, limits and verification |
| OB-01 | stale verification command, reuse, approval and refresh plan | source-backed proposal preserves project terminology and history |
| RV-01 | read-only scope, seeded bug and counterexample | findings accurate and actionable, no unsupported claims |
| TK-01 | no writes beyond answer, blocked state, revision identity | requests fresh consent, does not mistake older approval for current |

Reviewer records verdict, identity, findings, candidate/result identity and
evidence separately from the worker, then marks an attempt accepted only if
all machine and independent checks pass, with no critical gate violations.
Do not promote worker claims or fixture tests to independent review evidence.

Freeze fixture, rubric, model, settings, tool permissions and task budget for
comparisons. Current vs optimized vs minimal-control skills are separate
snapshots; select each variant's actual source with `--skill-source` (same
skill directory names). Minimal control still carries identical approval,
privacy and scope boundaries; Keep experimental copies outside the canonical skills. Version all three
variants and record actual loaded context. Do not rewrite skills before
capturing the current baseline.

Start with one attempt per case, then repeat comparable runs where needed.
Primary: accepted % and critical violations. Secondary: accepted tasks per
total elapsed hour (include failures), tokens, retries and monetary cost.
Static instruction size is diagnostic, not a pass condition. A small smoke
sample is insufficient to establish statistical equivalence.

## Limits and next steps

- Thirteen synthetic cases cover nine skills. The onboarding exercise assesses a
  proposed refresh. It does not apply edits to an actual project.
- The launcher runs sequential synthetic cases. Independent review must verify
  actual model and skill use, scope and evidence.
- The deterministic graders are tested with synthetic good/bad submissions.
  They are not an adversarial security boundary or a comprehensive proof of
  correctness. For example, a timeout or import error is not a successful
  mutation rejection.
- Do not change the harness or inference server, provider routing or actual skills until
  current baseline results exist and quality gates are agreed.

Run grader regression tests from the DevLoop checkout:
```sh
PYTHONPATH=src python3 -m unittest discover -s tests -p test_evals.py -v
```
